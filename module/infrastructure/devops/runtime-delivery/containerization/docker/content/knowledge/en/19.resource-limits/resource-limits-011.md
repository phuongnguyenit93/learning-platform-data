# Kiểm tra hành vi ứng dụng khi bị giới hạn thay vì chỉ đo lúc nhàn rỗi

## 1. Vấn đề: container “nhàn rỗi, ít RAM” chưa chắc vận hành tốt

Một API chạy trong Docker thường hiển thị vài chục MiB RAM, gần 0% CPU khi không có request. Người vận hành nhìn `docker stats`, thấy các chỉ số thấp rồi kết luận “container có thể chạy ổn với giới hạn 128 MiB và 0,25 CPU”. Nhưng vào giờ cao điểm, API xử lý nhiều request cùng lúc, gom rác (GC), ghi log, mã hóa TLS và sử dụng connection pool. Khi đó, ứng dụng có thể:

- Đáp ứng p50 tốt nhưng **p95/p99 latency tăng mạnh** vì tranh chấp CPU.
- Có tốc độ xử lý giảm do **CPU throttling**; hàng đợi request dài thêm dù CPU của toàn host vẫn chưa quá tải.
- Bị **OOM kill** khi lượng memory vượt giới hạn cgroup; container khởi động lại, request đang xử lý thất bại.
- Thất bại khi tạo process/thread mới vì **PIDs limit** hoặc đạt giới hạn file descriptors/sockets.
- Chậm hoặc lỗi khi ghi file vì giới hạn I/O, hết dung lượng, quota hoặc các dịch vụ ngoài không đáp ứng.
- Không vượt qua startup probe/healthcheck do ứng dụng khởi động chậm hơn khi tài nguyên bị siết.
- Phục hồi kém sau khi vượt ngưỡng tải, khiến rollout và autoscaling không kịp.

**Cốt lõi:** Resource limits là một điều kiện vận hành tác động đến *hành vi theo thời gian*, không phải chỉ một con số trên trang cấu hình. Đo một container khi không có workload không chứng minh được ứng dụng đạt **service-level objectives (SLO)** ở tải mục tiêu.

Bài thuộc chương **Giới hạn tài nguyên** trong module `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER`. Nó áp dụng kiến thức Docker Engine, container runtime, Linux cgroups, Dockerfile/Compose, theo dõi vận hành và kiểm soát bảo mật/tài nguyên để tạo **bằng chứng kiểm thử có thể lặp lại** trước khi đưa một cấu hình limits vào môi trường thật.

Sau bài này, bạn có thể:

1. Giải thích vì sao phải kiểm thử dưới **giới hạn CPU, memory, PIDs và tài nguyên liên quan**, thay vì chỉ đo ở trạng thái nhàn rỗi.
2. Phân biệt **giới hạn cứng**, **mức ưu tiên tương đối**, **reservation** và **mức dùng thực tế**.
3. Thiết kế kịch bản baseline, tải ổn định, tải đỉnh, startup, degradation và recovery.
4. Thu thập latency p50/p95/p99, throughput, error rate, CPU throttling, memory events, OOM, số process và thời gian phục hồi.
5. Kiểm tra cấu hình bằng `docker inspect`, theo dõi bằng `docker stats`, log và số liệu cgroup phù hợp phiên bản.
6. Dùng `docker run` hoặc Docker Compose đặt giới hạn, rồi tạo tải **có kiểm soát** và so sánh cùng một workload.
7. Nhận diện lỗi CPU bị siết, OOM, process spawn thất bại, timeout và tình trạng healthcheck lặp.
8. Đưa ra quyết định về limits dựa trên SLO, độ an toàn host và quan sát hệ thống thực tế.

> **An toàn:** Chỉ thực hành trên Docker Engine/lab được phép, không sử dụng production host, không chạy vòng lặp tạo tải vô hạn, không dùng `--privileged` hoặc tắt OOM protection để “qua bài”. Các lab CPU/PIDs bên dưới giới hạn thời gian và số lượng công việc; lab OOM có chủ ý có thể làm container bị kill và **chỉ nên chạy trên host còn đủ tài nguyên**. Không có lệnh nào được thực thi trên host trong nội dung bài học này.

## 2. Tư duy đúng: workload, limits và chất lượng dịch vụ là ba lớp

```mermaid
flowchart TD
    W["Workload\nrequest rate, concurrency,\npayload, background jobs"] --> R["Ứng dụng và runtime\nthreads, GC, queues, I/O"]
    L["Docker/cgroup limits\nCPU, memory, PIDs, I/O"] --> R
    R --> O["Quan sát\nlatency, throughput, errors,\nCPU throttle, OOM, restarts"]
    O --> D{"Đạt SLO tại tải mục tiêu?"}
    D -->|Không| A["Tìm bottleneck,\nđiều chỉnh app/limits"]
    D -->|Có| V["Kiểm tra spike/recovery\nvà lưu bằng chứng"]
```

Một kết quả kiểm thử chỉ có ý nghĩa khi biết **tải đầu vào** và **giới hạn đang được áp dụng**. Ví dụ `docker stats` hiển thị 100 MiB RAM không đủ đánh giá nếu không biết giới hạn container là 128 MiB hay 2 GiB, tốc độ request bao nhiêu và ứng dụng có đang trả lỗi hay không.

### 2.1. Đặt câu hỏi đúng trước khi cấp tài nguyên

| Câu hỏi | Ví dụ thông tin cần biết |
| --- | --- |
| Ứng dụng phải phục vụ bao nhiêu tải? | 100 requests/s, 20 concurrent clients, payload 16 KiB |
| Yêu cầu chất lượng là gì? | p95 latency dưới 300 ms; error rate dưới 1% |
| Ngưỡng tài nguyên là gì? | 0,5 CPU, 256 MiB memory, 64 PIDs |
| Giới hạn có được thực thi không? | `docker inspect`, cgroup files, logs, events |
| Điều gì xảy ra khi quá tải? | Backpressure, HTTP 429/503, timeout, crash, OOM |
| Phục hồi ra sao khi tải giảm? | Queue rút ngắn, latency ổn định, không phải restart thủ công |
| Có ảnh hưởng tới hệ thống khác không? | CPU host contention, memory pressure, IO saturation |
| Kết quả có thể tái lập không? | Image digest, config, workload, host/kernel/daemon version |

Không đánh đồng “đã thiết lập limit” với “đã xác nhận ứng dụng **chịu được** limit”.

### 2.2. Nhàn rỗi, tải bình thường, tải đỉnh và vượt công suất

Có ít nhất bốn chế độ đáng đo:

1. **Idle/baseline:** Không có request hoặc ít background jobs; chỉ xác định chi phí nền.
2. **Expected load:** Mô phỏng tải điển hình; đây là điểm chính để so với SLO.
3. **Peak/burst:** Request tăng tạm thời, concurrent work và độ dao động tăng; kiểm tra headroom.
4. **Overload/recovery:** Tải vượt năng lực rồi giảm; ứng dụng có fail gracefully, timeout có giới hạn và phục hồi không?

Một service có thể ổn ở expected load nhưng p99 tăng đột ngột khi peak. Một service khác có thể giữ latency của request đã nhận nhưng từ chối request mới bằng 429/503 khi quá tải; tùy chính sách sản phẩm, đó có thể là cơ chế **bảo vệ có kiểm soát**, không nhất thiết xấu hơn việc để tất cả request timeout.

## 3. Hiểu giới hạn CPU và ý nghĩa CPU throttling

Trên Linux Docker Engine, những giới hạn runtime thường được thực thi qua **cgroups** của kernel. Chi tiết giao diện khác giữa cgroup v1/v2 và cấu hình Docker, nhưng mục đích chung là phân bổ/kiểm soát tài nguyên của nhóm process trong container.

### 3.1. `--cpus`: giới hạn CPU time trung bình

```bash
# Ví dụ cú pháp cho một container Linux.
docker run --rm --cpus=0.50 alpine:3.21 true
```

`--cpus=0.50` thường tương ứng một quota CFS tương đương **0,5 CPU time trên mỗi kỳ phân bổ**. Nó không có nghĩa container được “chạy trên đúng nửa một core vật lý” hoặc một tiến trình luôn có mức sử dụng CPU phẳng 50%. Khi ứng dụng đòi CPU vượt quota, kernel có thể **throttle** các tiến trình cho tới kỳ tiếp theo.

Mục đích cần kiểm thử là tác động lên **thời gian xử lý request, độ trễ xếp hàng và throughput**, không chỉ tỷ lệ CPU đang dùng.

### 3.2. So sánh quota, weight và CPU affinity

| Tùy chọn Docker | Vai trò | Điều dễ hiểu sai |
| --- | --- | --- |
| `--cpus=0.5` | Giới hạn khoảng CPU time được dùng | Không bảo đảm latency tốt hay phân phối core cố định |
| `--cpu-quota` / `--cpu-period` | Điều khiển quota/period ở mức thấp hơn | Không nên tùy tiện trộn với `--cpus` nếu không rõ tương tác |
| `--cpu-shares` | Trọng số ưu tiên CPU **tương đối** khi có cạnh tranh | Không phải hard cap CPU tuyệt đối |
| `--cpuset-cpus="0,1"` | Chỉ định tập CPU logic được phép chạy | Không tương đương 2 CPU quota và không bảo đảm CPU luôn rảnh |
| `--cpu-rt-runtime` / real-time options | Cấu hình scheduling chuyên biệt trên hệ thống hỗ trợ | Không phù hợp để “sửa” CPU throttling tùy tiện |

Ví dụ một container có `--cpu-shares=256` vẫn có thể dùng gần một CPU hoặc hơn khi host còn rảnh, tùy workload và cấu hình. Nếu cần giới hạn chi phí CPU có thể kiểm chứng, `--cpus`/quota thường phù hợp hơn weight.

### 3.3. Vì sao CPU% không đủ?

Giả sử container bị giới hạn 0,5 CPU nhưng luôn muốn dùng nhiều CPU. Một số công cụ biểu diễn CPU% theo quy ước **100% ≈ một CPU logic**, nên số 50% trong `docker stats` có thể tương ứng container đang dùng hết quota 0,5 CPU. Trong khi đó, toàn host vẫn có nhiều core rảnh.

Nếu chỉ thấy 50% rồi kết luận “CPU mới dùng một nửa, cần tối ưu chỗ khác”, bạn sẽ bỏ sót **throttling**. Cần xem `cpu.stat` (khi khả dụng) và quan sát latency/throughput tại cùng mức tải.

### 3.4. Cgroup v2: các counter hữu ích

Trên một số Linux Docker Engines dùng cgroup v2, từ container/nhóm cgroup có thể đọc:

```bash
# Ví dụ đọc cgroup trong container Linux hỗ trợ giao diện này.
cat /sys/fs/cgroup/cpu.max
cat /sys/fs/cgroup/cpu.stat
```

`cpu.max` thể hiện quota/period (có thể là `max` khi không giới hạn). `cpu.stat` có thể chứa các trường như:

```text
usage_usec ...
user_usec ...
system_usec ...
nr_periods ...
nr_throttled ...
throttled_usec ...
```

`nr_throttled` và `throttled_usec` hỗ trợ nhận biết thời gian/chỉ số bị quota CPU siết. Hãy so **hiệu số counter trước và sau bài tải**, không lấy một snapshot tích lũy rồi gán nguyên nhân cho request gần nhất.

Trong cgroup v1, các file/counter và đơn vị có thể khác, ví dụ `cpu.stat` thường có `throttled_time` theo nanoseconds. Rootless Docker, Windows containers và cgroup namespace cũng có khác biệt; nếu file không tồn tại, không khẳng định “Docker không enforce limit” mà phải kiểm tra host/kernel/driver.

## 4. Giới hạn bộ nhớ: OOM không phải chỉ là “RAM đã dùng cao”

### 4.1. `--memory`, reservation và swap

| Tùy chọn | Mục đích | Cần lưu ý |
| --- | --- | --- |
| `--memory=256m` | Giới hạn cứng lượng memory do cgroup kiểm soát | Vượt giới hạn trong điều kiện thích hợp có thể gây OOM |
| `--memory-reservation=192m` | Ngưỡng/đặt trước theo cơ chế mềm, có tác dụng khi có áp lực bộ nhớ | Không phải giới hạn cứng như `--memory` |
| `--memory-swap=256m` cùng `--memory=256m` | Giới hạn tổng memory+swap bằng memory limit (khi có hỗ trợ) | Thường có tác dụng không cho container dùng thêm swap |
| `--memory-swap=-1` | Cho phép swap theo cơ chế host/daemon khi có hỗ trợ | Cần hiểu rủi ro latency và khả năng hệ thống |
| `--memory-swappiness` | Điều chỉnh mức ưu tiên swap trên hệ thống hỗ trợ | Không phải cách thay thế sửa leak/thiếu RAM |
| `--oom-kill-disable` | Can thiệp hành vi OOM kill | **Không nên tắt** khi chưa có kiểm soát memory/cgroup kỹ; có thể gây ảnh hưởng host |

Ví dụ:

```bash
# Ví dụ cấu hình: 256 MiB memory và không có headroom swap thêm.
docker run --rm \
  --memory=256m \
  --memory-swap=256m \
  alpine:3.21 true
```

Mỗi lựa chọn cần xác minh trên Docker Engine và cgroup version đang sử dụng. `--memory-swap` không có nghĩa “được thêm 256 MiB swap” khi nó **bằng** memory limit; thông thường giá trị này là **tổng memory + swap**. Nếu host không bật swap hoặc kernel/rootless có giới hạn, hành vi cụ thể khác.

### 4.2. Memory của ứng dụng không chỉ là heap được báo trong runtime

Khi phân tích container, cần xem:

- Heap của JVM/Node.js/Python và các vùng memory do runtime quản lý.
- Native allocations, TLS buffers, JIT/code cache, thread stacks, memory-mapped files.
- Filesystem page cache và các loại kernel memory được cgroup tính vào accounting tùy kernel.
- Số request đồng thời, size request/response, queues, caches và connection pools.
- Child processes/background workers.
- Memory spikes khi startup, biên dịch, migration, compaction hoặc GC.

Ví dụ JVM đặt `-Xmx256m` **không chứng minh** một container giới hạn 256 MiB sẽ an toàn: JVM còn dùng metaspace, thread stacks, direct buffers và native memory ngoài Java heap. Tương tự, việc Python app có RSS thấp khi idle không chứng minh request payload lớn không kích hoạt OOM.

### 4.3. OOMKilled, exit code và chứng cứ

Khi kernel cgroup memory OOM killer chấm dứt một tiến trình quan trọng của container, container có thể thoát; trường `State.OOMKilled` đôi khi được Docker đánh dấu `true`. Exit code `137` thường là 128 + SIGKILL(9), nhưng **exit 137 không đủ chứng minh OOM** vì có thể bị `docker kill` hoặc một nguyên nhân SIGKILL khác.

```bash
docker inspect --format \
  'state={{.State.Status}} exit={{.State.ExitCode}} oom={{.State.OOMKilled}}' \
  TEN_CONTAINER
```

Chỉ thay `TEN_CONTAINER` bằng một container được phép kiểm tra. Kết hợp logs, events, kernel/cgroup memory events và thời điểm request để xác định nguyên nhân. Nếu container được chạy với `--rm` và đã thoát, có thể không còn đối tượng để inspect; trong lab OOM có chủ đích, **không dùng `--rm`** trước khi đọc kết quả.

### 4.4. Cgroup memory counters

Trên cgroup v2 Linux, có thể thấy:

```bash
cat /sys/fs/cgroup/memory.max
cat /sys/fs/cgroup/memory.current
cat /sys/fs/cgroup/memory.events
```

`memory.events` có thể chứa `high`, `max`, `oom`, `oom_kill`. Các bộ đếm phản ánh **tích lũy của cgroup trong vòng đời được quan sát**, vì vậy cần đo sự thay đổi sau khi tạo tải. Không suy rằng mọi memory spike đều dẫn đến OOM hoặc mọi lần OOM đều thoát cả container: kernel có thể kill một tiến trình con trong khi PID 1 còn sống.

`docker stats` cho góc nhìn nhanh, nhưng cách hiển thị memory usage/cache có khác biệt giữa Docker CLI và kernel/cgroup version. Đừng dùng một số trên `docker stats` làm phép chứng minh trực tiếp rằng **memory.max chắc chắn không bị chạm**.

## 5. Những tài nguyên khác có thể phá SLO dù CPU/RAM bình thường

### 5.1. Giới hạn PID/process/thread

`--pids-limit` kiểm soát số **tasks/processes/threads** mà cgroup có thể sử dụng theo semantics kernel, không phải “số microservices được chạy”. Một ứng dụng tạo thread pool quá lớn có thể gặp lỗi không tạo được thread/process ngay cả khi memory và CPU còn đủ.

```bash
# Giới hạn dành cho một process ngắn hạn.
docker run --rm --pids-limit=64 alpine:3.21 true
```

Khi đạt giới hạn, ứng dụng có thể thấy `Resource temporarily unavailable`, `fork failed` hoặc thông báo runtime “unable to create native thread”. Cần kiểm tra thread pools, worker count, concurrency và cgroup `pids.current`/`pids.max` khi có hỗ trợ.

### 5.2. File descriptors, sockets và `ulimit`

Một web server mở connection, log file, pipes và sockets sử dụng file descriptors (FDs). Khi đạt giới hạn `nofile`, có thể gặp `Too many open files` dù RAM còn trống.

```bash
# Ví dụ giới hạn 1024 file descriptors, cho tiến trình ngắn hạn.
docker run --rm \
  --ulimit nofile=1024:1024 \
  alpine:3.21 true
```

Giới hạn FD khác với PIDs limit. Không sửa lỗi bằng cách tăng vô hạn `nofile`: trước tiên kiểm tra connection leaks, giới hạn pool và hành vi đóng sockets khi timeout.

### 5.3. Block I/O, filesystem và dependency ngoài

Một database có thể chậm khi storage bị contention, IOPS/throughput giới hạn hoặc filesystem gần đầy. Docker có các tùy chọn `--blkio-weight`, `--device-read-bps`, `--device-write-bps` trong các môi trường và driver hỗ trợ, nhưng chúng phụ thuộc **block device thật** và không tương đương giới hạn tốc độ của mọi kiểu filesystem/remote volume.

Lưu ý các giới hạn tài nguyên I/O cũng có thể đến từ orchestrator, cloud volume, storage class, network filesystem hoặc database server bên ngoài Docker. Không kết luận “cần thêm CPU” chỉ vì request chậm khi bottleneck thực tế là disk/network I/O.

### 5.4. Process limits và thời điểm startup

Giới hạn tài nguyên áp dụng từ khi container khởi chạy có thể khiến:

- Startup dài hơn, service bị healthcheck đánh fail dù sau đó có thể ổn.
- Image init script không fork được process phụ do PIDs limit.
- Runtime JIT/GC trong JVM chậm hoặc thất bại khi cấp phát.
- Tác vụ migration/compaction chạm memory đỉnh trước khi service sẵn sàng.
- Sidecar hoặc agent cạnh tranh cùng host, khiến latency biến động.

Do đó, **startup và recovery** phải là một phần của bài thử limits, không chỉ steady-state load.

## 6. Thiết kế bài kiểm thử giới hạn có bằng chứng

Kiểm thử resource limits không nên chỉ là “chạy ứng dụng, thấy `docker stats` không báo đỏ”. Để so sánh có ý nghĩa, **mỗi lần thử** cần ghi đủ workload, cấu hình runtime, môi trường và kết quả ứng dụng.

### 6.1. Xác định một SLO minh họa

Giả sử một HTTP API có yêu cầu tại tải mục tiêu:

| Chỉ số | Ngưỡng ví dụ (không phải tiêu chuẩn chung) |
| --- | --- |
| Throughput phục vụ | Ít nhất 60 requests/s với dữ liệu kiểm thử chuẩn |
| p95 latency | Không vượt 300 ms |
| p99 latency | Không vượt 750 ms |
| Error rate | Dưới 1%, tính cả timeout và HTTP 5xx ngoài kỳ vọng |
| Memory OOM | 0 lần trong thời gian tải chuẩn |
| Recovery | Quay về p95 dưới 300 ms trong vòng 30 giây sau khi giảm tải |
| Readiness | Trở thành ready trong 20 giây sau khi start/recreate |

Các ngưỡng **chỉ minh họa** để học cách thiết kế phép thử. Ứng dụng thật phải có SLO dựa vào người dùng, loại workload, chi phí hạ tầng và dữ liệu vận hành. Nếu chỉ đo 10 requests, p99 gần như vô nghĩa; chọn lượng mẫu/thời gian đủ cho tail latency.

### 6.2. Phân biệt offered load và achieved throughput

Một load generator gửi **80 requests/s** nhưng ứng dụng chỉ trả lời thành công **55 requests/s** không có nghĩa “55 req/s là ổn” nếu 25 req/s còn lại đang timeout, rơi hàng đợi hoặc chưa kết thúc.

Cần ghi:

- **Offered load:** số request mà test client đã cố gửi trên giây.
- **Successful throughput:** số request hoàn tất thành công trên giây.
- **Concurrent in-flight requests:** số request đang xử lý/chờ.
- **Latency distribution:** p50/p95/p99 theo cùng tập request với cách tính minh bạch.
- **Failures:** HTTP error codes, client timeout, connection error, retry; tránh chỉ đếm 200.
- **Backpressure:** thời gian chờ hàng đợi, HTTP 429/503, giới hạn connection pool.

Khi load generator **closed-loop** (mỗi worker chờ xong request trước khi gửi request mới), tốc độ phát sinh request tự giảm khi server chậm. Điều này có thể che phần quá tải so với một hệ thống tiếp nhận **open-loop arrivals** cố định. Phép thử closed-loop vẫn hữu ích, nhưng phải ghi rõ loại load model và không nhầm throughput đạt được với tốc độ yêu cầu đã định.

### 6.3. Ma trận so sánh các mức giới hạn

Một bộ test có thể gồm:

| Kịch bản | CPU limit | Memory limit | Concurrency | Điều cần quan sát |
| --- | --- | --- | --- | --- |
| A — Reference | 1 CPU | 512 MiB | 4 | Hành vi tải chuẩn với headroom tương đối |
| B — CPU chặt | 0,5 CPU | 512 MiB | 4 | Throttling, p95, throughput |
| C — Memory chặt | 1 CPU | 256 MiB | 4 | Peak RSS/cgroup memory, GC, errors |
| D — Đồng thời siết | 0,5 CPU | 256 MiB | 8 | Queue, tail latency, retries |
| E — Tải đỉnh | 0,5 CPU | 256 MiB | 16 trong 20 giây | Cách từ chối/chờ và thời gian phục hồi |

Đây là **khung thiết kế**, không có nghĩa mọi ứng dụng đủ điều kiện chạy ở những mức memory trên. Nếu ứng dụng có yêu cầu khởi động tối thiểu 1 GiB hoặc nhiều threads, phải chọn giới hạn khả thi và có khoảng an toàn. Không chạy bài test tới mức gây OOM trên Docker host dùng chung.

### 6.4. Giữ các biến khác ổn định

Để quy kết tác động cho limits:

1. Pin **image digest** hoặc cùng một build artifact cho mọi kịch bản.
2. Dùng cùng source commit, Dockerfile, environment, data volume snapshot và cấu hình app.
3. Giữ host/kernel/Docker Engine/cgroup version, số instance và external dependencies ổn định khi có thể.
4. Warm up application/JIT/cache theo cách có chủ đích; đo riêng cold start.
5. Dùng cùng client workload, concurrency, duration và payload.
6. Chạy lại nhiều lần, ghi median/range và tránh kết luận từ một lần nhiễu.
7. Tránh cạnh tranh từ container khác; nếu không cô lập được host, **ghi nhận host load**.
8. Theo dõi quá trình sau khi dừng tải để phát hiện memory không được giải phóng, backlog và failures kéo dài.

Nếu tăng concurrency và giảm CPU trong cùng một lần mà không có kịch bản tách biệt, khó biết biến nào gây regression. Có thể dùng thiết kế factorial nhiều yếu tố sau khi baseline đơn biến đã rõ.

### 6.5. Các pha workload cần đo

```mermaid
flowchart LR
    Start["Start/recreate\ncold start"] --> Warm["Warm-up\ncache/JIT/connection"]
    Warm --> Normal["Tải mục tiêu\nsteady state"]
    Normal --> Peak["Burst/peak\nhigher concurrency"]
    Peak --> Down["Giảm tải\nrecovery"]
    Down --> Verify["SLO + health + logs\nso sánh trước/sau"]
```

Một bài thực nghiệm điển hình:

- 10–30 giây warm-up (không tính vào số đo SLO chính, nhưng ghi thành thước đo startup riêng).
- 30–120 giây steady state ở tải mục tiêu.
- 10–30 giây burst tải đỉnh (không cần vượt công suất host).
- 30–60 giây recovery để xem latency và errors có quay lại trạng thái bình thường.
- Lặp lại với giới hạn khác, **không thay workload**.

Thời lượng trên là gợi ý học tập, không phải chuẩn test hiệu năng production. Kiểm thử soak/leak cần thời gian dài hơn và môi trường cô lập hơn.

## 7. Quan sát đúng dữ liệu: `docker stats`, inspect, logs và cgroups

### 7.1. `docker stats` theo dõi thời gian thực

```bash
docker stats TEN_CONTAINER

# Chỉ lấy một snapshot:
docker stats --no-stream TEN_CONTAINER
```

Đổi `TEN_CONTAINER` thành tên/ID của container lab. Các trường thường có:

| Cột | Cách dùng khi phân tích |
| --- | --- |
| `CPU %` | Nhìn mức CPU tương đối và sự thay đổi khi tăng tải |
| `MEM USAGE / LIMIT` | Theo dõi usage và giới hạn cgroup theo cách Docker CLI trình bày |
| `MEM %` | Cảnh báo headroom đang nhỏ; không thay memory.events |
| `NET I/O` | Gợi ý traffic mạng, không thay latency/end-to-end requests |
| `BLOCK I/O` | Gợi ý hoạt động đọc/ghi thiết bị, không phải độ trễ storage |
| `PIDs` | Số tasks/threads theo Docker stats, giúp phát hiện tăng bất thường |

Một **snapshot** lúc container đang nghỉ chỉ mô tả thời điểm đó. Trong tải đỉnh, nên lấy **chuỗi số liệu qua thời gian** và gắn timestamp với load generator/logs. `docker stats` không cung cấp trực tiếp p95 API, GC pause, OOM events hoặc thời gian CPU throttling.

### 7.2. Xem limits đã được Docker Engine ghi nhận

```bash
docker inspect --format \
  'memory={{.HostConfig.Memory}} swap={{.HostConfig.MemorySwap}} nanocpus={{.HostConfig.NanoCpus}} pids={{.HostConfig.PidsLimit}}' \
  TEN_CONTAINER
```

Một số cấu hình còn dùng `CpuQuota`/`CpuPeriod`, `CpusetCpus` hoặc `Ulimits`. Giá trị memory thường được API lưu bằng **bytes**, `NanoCpus` là biểu diễn mức CPU quota ở đơn vị nanocpus trên những phiên bản/hình thức áp dụng tương ứng.

Phân biệt ba tầng:

1. **Requested config:** Lệnh `docker run`/Compose bạn đã khai báo.
2. **Observed HostConfig:** Docker Engine lưu những field giới hạn nào.
3. **Effective enforcement:** Cgroup/kernel hiện có thật sự thực thi giới hạn không; xác minh thông qua counters và hành vi khi có tải.

Không tuyên bố “đã enforce” chỉ vì `compose.yaml` có chữ `limits` nhưng không kiểm tra container đang chạy.

### 7.3. Đọc counters CPU/PIDs/memory theo cgroup version

Trong lab Linux dùng cgroup v2:

```bash
# Khi container còn đang chạy, và /sys/fs/cgroup được mount phù hợp:
docker exec TEN_CONTAINER sh -c '
  cat /sys/fs/cgroup/cpu.stat
  cat /sys/fs/cgroup/memory.events
  cat /sys/fs/cgroup/pids.current
  cat /sys/fs/cgroup/pids.max
'
```

Nếu thiếu file, hãy kiểm tra cgroup v1/v2, rootless mode, systemd/cgroup namespace hoặc container OS. Đừng thêm `--privileged` để ép truy cập cgroup counters trong bài thực hành. Với sản xuất, dùng telemetry của host/orchestrator đã được phê duyệt, thay vì trao nhiều quyền debug cho app container.

### 7.4. Logs, trạng thái container, events

```bash
docker logs --tail 100 TEN_CONTAINER

docker inspect --format \
  'status={{.State.Status}} exit={{.State.ExitCode}} oom={{.State.OOMKilled}} restarts={{.RestartCount}}' \
  TEN_CONTAINER
```

Một số lỗi PIDs/FD không làm container thoát: ứng dụng vẫn chạy nhưng từ chối request hoặc ghi log lỗi tạo thread/socket. Ngược lại, OOM kill có thể chấm dứt một process trong container trước khi PID 1 thoát. Cần xem **tổng hợp** trạng thái, logs, cgroup events và chỉ số ứng dụng.

`docker events` cũng hỗ trợ quan sát các sự kiện Docker trong khoảng thời gian thử, nhưng không phải mọi lần kernel throttle hay mọi memory allocation đều xuất hiện như một Docker event. Muốn audit chính xác, lưu timestamps và log/metrics ở hệ thống quan sát phù hợp.

### 7.5. Các metric ứng dụng cần có

```text
request_duration_seconds_bucket{...}   # Histogram cho latency
http_requests_total{status="200",...}   # Số request theo status
in_flight_requests{...}                # Request đang xử lý
queue_depth{...}                       # Backlog
process_resident_memory_bytes{...}     # RSS ở mức process nếu có
runtime_gc_pause_seconds{...}          # GC pause nếu runtime hỗ trợ
```

Tên metric trên chỉ là **minh họa kiểu telemetry**, không phải tên bắt buộc của Docker hay mọi framework. Nên dùng OpenTelemetry/Prometheus hoặc hệ thống quan sát được tổ chức chọn, kết hợp Docker/cgroup metrics với data client gửi request. Không để biểu đồ CPU là nguồn dữ liệu duy nhất.

## 8. Lab CPU: tạo tải hữu hạn và quan sát quota

Lab này dùng image Python công khai, không cần sửa source trong repository và không tạo traffic mạng tới người khác. Mục đích là chứng minh **CPU workload bị giới hạn 0,5 CPU có thể bị throttling** và cần đo thời gian hoàn tất/tốc độ công việc.

> **Điều kiện:** Docker Engine Linux hỗ trợ CPU quota; host lab có CPU còn rảnh; container image `python:3.12-alpine` được phép pull. Không chạy song song với benchmark quan trọng khác. Bài test chỉ chạy khoảng 20 giây mỗi lần và sử dụng một Python process chính.

### 8.1. Chạy công việc CPU-bound với quota 0,5 CPU

Trên shell POSIX:

```bash
docker run -d \
  --name rl-cpu-demo \
  --cpus=0.5 \
  --memory=128m \
  python:3.12-alpine \
  python -u -c '
import itertools
import time
start = time.monotonic()
end = start + 20
count = sum(1 for _ in itertools.takewhile(
    lambda _: time.monotonic() < end, itertools.count()
))
print("iterations=", count, "wall_seconds=", time.monotonic() - start)
'
```

Đây là workload **CPU-bound tổng hợp**, không đo hiệu năng của API thật. Nó kết thúc theo đồng hồ monotonic, không dùng vòng chạy vô hạn. Bộ đếm iteration của Python không đại diện cho số request/s của ứng dụng khác.

### 8.2. Quan sát khi container còn chạy

Ngay sau lệnh start, ở một terminal khác hoặc cùng terminal:

```bash
docker stats --no-stream rl-cpu-demo

# Trên cgroup v2 Linux, nếu file khả dụng:
docker exec rl-cpu-demo \
  sh -c 'cat /sys/fs/cgroup/cpu.max; cat /sys/fs/cgroup/cpu.stat'
```

Để so sánh counter, đọc `cpu.stat` đầu và cuối bài test khi container còn chạy. Nếu lệnh `docker exec` báo container đã thoát (sau khoảng 20 giây), đó là vấn đề **thời điểm lấy mẫu**, không chứng minh CPU throttling không tồn tại.

### 8.3. Xem kết quả và so với quota khác

```bash
docker wait rl-cpu-demo
docker logs rl-cpu-demo

docker inspect --format \
  'nanocpus={{.HostConfig.NanoCpus}} state={{.State.Status}} exit={{.State.ExitCode}}' \
  rl-cpu-demo
```

Bạn có thể lặp lại với một container **khác** dùng `--cpus=1.0` và cùng chương trình/duration để so sánh iterations, nhưng phải đảm bảo host load và điều kiện thử tương đương. Con số không tỉ lệ hoàn hảo 2:1 vì runtime overhead, CPU frequency, scheduler, JIT/interpreter, cache và môi trường ảo hóa.

Dọn container lab:

```bash
docker rm rl-cpu-demo
```

### 8.4. Kết luận đúng từ bài thử

- Thấy CPU quanh 50% với quota 0,5 CPU có thể là **đã dùng hết quota** theo cách hiển thị của Docker.
- `nr_throttled` tăng cho thấy giới hạn CPU đã tác động đến các kỳ lập lịch theo cơ chế đó.
- Điều quan trọng với ứng dụng thật là **latency/throughput/errors** khi chịu tải; không tự kết luận dựa trên vòng lặp Python.
- Nếu production có nhiều cores, 0,5 CPU quota vẫn có thể làm một service nhạy tail latency bị chậm vì các khoảng bị throttle.

## 9. Lab memory: minh họa OOM trong container có giới hạn

Lab này **cố ý cấp phát vượt giới hạn** để hiểu cách đọc trạng thái OOM. Chỉ chạy trên Docker host/lab được phép, còn dư RAM và không phục vụ dữ liệu quan trọng. Không thử trên production, CI runner dùng chung hoặc máy đang thiếu bộ nhớ.

### 9.1. Tạo một container có hard memory limit

```bash
docker run \
  --name rl-mem-oom \
  --memory=64m \
  --memory-swap=64m \
  python:3.12-alpine \
  python -c 'x = bytearray(128 * 1024 * 1024); print(len(x))'
```

Python thử cấp phát một `bytearray` khoảng 128 MiB trong container bị giới hạn 64 MiB. Trên Linux cgroup hỗ trợ, kernel có thể kill Python do memory cgroup OOM. Tình huống thực tế còn phụ thuộc bộ cấp phát, kernel/cgroup, memory accounting và host swap configuration.

**Không dùng `--rm`** ở đây: cần giữ đối tượng container đã dừng để inspect nguyên nhân. Đừng tắt OOM killer hoặc nới giới hạn host chỉ để đảm bảo lệnh thành công; **thất bại là điều cần quan sát**.

### 9.2. Kiểm tra sau khi bị chấm dứt

```bash
docker ps -a --filter name=rl-mem-oom

docker inspect --format \
  'exit={{.State.ExitCode}} oom={{.State.OOMKilled}} error={{.State.Error}}' \
  rl-mem-oom

docker logs rl-mem-oom
```

Trong nhiều trường hợp, `OOMKilled=true` và `ExitCode=137` được ghi nhận. Nhưng **không áp một kết quả duy nhất cho mọi Docker host**. Một số cấu hình có thể báo exception cấp phát thay vì OOM kill, và exit 137 cũng có thể do tín hiệu SIGKILL khác. Muốn xác định, cần so metadata với cgroup memory events/logs của kernel và thời điểm thử.

### 9.3. Suy luận từ sự cố OOM

Một memory limit quá thấp có thể gây:

- Restart loop nếu có `--restart=always`/Compose restart policy.
- Mất request đang xử lý, retry storm, tăng tải sang instance khác.
- Mất trạng thái **trong RAM**, trong khi volume bền vững có vòng đời khác.
- Tăng latency trước khi kill do reclaim/GC, làm mất headroom cho peak.
- Readiness/liveness không ổn định nếu PID 1 hoặc process khác bị kill.

Không nên chọn memory limit chỉ bằng số RAM idle. Hãy đo **mức đỉnh và phân phối memory khi có tải**, bao gồm native buffers/GC/overheads, rồi chừa headroom theo chính sách.

### 9.4. Dọn đối tượng lab

```bash
docker rm rl-mem-oom
```

Chỉ xóa container tên `rl-mem-oom` do bài thực hành vừa tạo. Nếu container đang chạy ngoài dự kiến, kiểm tra trước; không dùng `docker system prune -a`.

## 10. Lab PIDs: tạo tối đa một số process có kiểm soát

Bài này minh họa failure khi tạo worker/process vượt `--pids-limit` mà **không** dùng fork bomb hay sinh vô hạn tiến trình.

### 10.1. Spawn giới hạn tối đa 16 child processes

```bash
docker run --rm \
  --pids-limit=8 \
  --memory=128m \
  python:3.12-alpine \
  python -u -c '
import subprocess
children = []
try:
    for i in range(16):
        try:
            child = subprocess.Popen(["sleep", "3"])
            children.append(child)
        except OSError as exc:
            print("spawn denied at", i, str(exc), flush=True)
            break
    for child in children:
        child.wait()
finally:
    for child in children:
        if child.poll() is None:
            child.terminate()
'
```

Tối đa 16 children, mỗi child chỉ chạy `sleep 3` và được đợi/thu hồi; số task thực tế bị cgroup cap 8 (còn tính cả process chính và các threads liên quan). Việc tạo process mới có thể thất bại với lỗi tương tự `Resource temporarily unavailable`.

Nếu bài lab diễn ra trên Docker host không hỗ trợ `pids.max` hoặc đã bị chính sách runtime khác siết, kết quả có thể khác. Không tìm cách tăng số lượng vô hạn để “thấy lỗi rõ hơn”.

### 10.2. Mối liên hệ với ứng dụng thật

Các framework web server có thể dùng thread pool, subprocess workers, shell scripts hoặc child processes để xử lý request. Nếu đạt PIDs limit:

- Container vẫn báo `running`, nhưng request mới không được phục vụ.
- App ghi log lỗi tạo thread/process hoặc cạn connection worker.
- Latency tăng vì hàng đợi công việc không có worker mới.
- Có thể deadlock/startup fail nếu runtime cần thêm thread để GC, logging, DNS hoặc xử lý tín hiệu.

Trong ứng dụng thật, theo dõi `pids.current`, `pids.events` (nếu có), số threads, mức concurrency và lỗi ứng dụng. Không nhầm `PIDs` trong `docker stats` với số **service instances** hoặc số HTTP requests.

## 11. Lab ứng dụng HTTP: đo độ trễ dưới giới hạn thay vì chỉ đọc CPU%

Ba lab trước cho thấy **cgroup hoạt động**. Bài này đi thêm một bước: đo **ứng dụng thật có nhận request**, áp đặt quota và so sánh latency/throughput/error rate.

Lab gồm:

- Một HTTP server Python chạy trên **port 8000 trong container**, xử lý một công việc CPU có thời lượng hữu hạn.
- Host binding `127.0.0.1:18083:8000`; chỉ dùng trên Docker host/desktop được phép.
- `--cpus`, `--memory`, `--pids-limit` để giới hạn tài nguyên.
- Một load generator Python standard library với **4 clients**, **20 giây**, timeout từng request.
- Kết quả gồm số request thành công/thất bại, achieved throughput, p50/p95/p99 và Docker metrics.

**Đây là công cụ học tập, không phải benchmark chuẩn hóa**: web server Python mẫu, host/VM khác nhau và client chạy cùng host có thể làm nhiễu kết quả. Không dùng số đo từ lab để suy ra năng lực của Java/Spring, Go, Node.js hoặc database production.

### 11.1. Tạo thư mục lab và file `app.py`

Tạo một thư mục độc lập trên máy học (không tạo tệp này trong workspace module của worker), rồi tạo `app.py`:

```python
import hashlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/health":
            payload = b"ok\n"
            status = 200
        elif self.path == "/work":
            digest = hashlib.pbkdf2_hmac(
                "sha256", b"training-input", b"fixed-salt", 60000
            )
            payload = digest.hex().encode("ascii") + b"\n"
            status = 200
        else:
            payload = b"not found\n"
            status = 404

        self.send_response(status)
        self.send_header("Content-Type", "text/plain")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

if __name__ == "__main__":
    ThreadingHTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
```

Đặc điểm thiết kế:

- `/health` chỉ xác nhận HTTP process đang phản hồi ở endpoint đơn giản.
- `/work` thực hiện thao tác băm có số vòng lặp **cố định**, để tạo công việc CPU-bound vừa phải.
- `ThreadingHTTPServer` tạo worker thread theo request, vì vậy vẫn cần **giới hạn concurrency ở client** và PIDs limit của container.
- Không đọc/ghi database, không gửi traffic đến Internet, không tự cấp phát RAM không giới hạn.
- `0.0.0.0:8000` là listener **bên trong container**; port host vẫn bind loopback ở bước run.
- Không coi endpoint `/health` thành kiểm chứng end-to-end về công việc `/work`: health có thể tốt khi tải công việc chính đang chậm.

### 11.2. Dockerfile tối giản

Tạo `Dockerfile` cùng thư mục:

```dockerfile
FROM python:3.12-alpine

WORKDIR /app
COPY app.py ./app.py

USER 10001:10001
EXPOSE 8000
CMD ["python", "-u", "/app/app.py"]
```

`EXPOSE 8000` chỉ mô tả cổng ứng dụng; host port được cung cấp qua `-p` lúc tạo container.

### 11.3. Build và chạy với mức giới hạn đầu tiên

```bash
docker build -t rl-http-lab:1.0 .

docker run -d \
  --name rl-http-api \
  --cpus=1.0 \
  --memory=256m \
  --pids-limit=64 \
  -p 127.0.0.1:18083:8000 \
  rl-http-lab:1.0

docker port rl-http-api
docker inspect --format \
  'memory={{.HostConfig.Memory}} nanocpus={{.HostConfig.NanoCpus}} pids={{.HostConfig.PidsLimit}}' \
  rl-http-api
```

Đọc readiness trên Docker host tương ứng:

```bash
curl --fail --silent --show-error http://127.0.0.1:18083/health
curl --fail --silent --show-error http://127.0.0.1:18083/work
```

Nếu Docker daemon là **remote host**, 127.0.0.1 của laptop không truy cập được loopback remote theo cách này. Hãy chạy client từ đúng Docker host, cấu hình một kênh kiểm thử được phê duyệt hoặc dùng Docker Desktop host forwarding tương ứng. Không mở `-p 0.0.0.0` cho cả mạng chỉ để đơn giản hóa lab.

### 11.4. Tạo load generator có thời lượng và concurrency giới hạn

Tạo `load.py` trong cùng thư mục lab. Chạy nó bằng Python 3 **trên Docker host hoặc môi trường client được phép truy cập host binding**:

```python
from concurrent.futures import ThreadPoolExecutor
from urllib.request import urlopen
import math
import time

URL = "http://127.0.0.1:18083/work"
CLIENTS = 4
DURATION_SECONDS = 20
REQUEST_TIMEOUT_SECONDS = 3

def worker(deadline):
    ok = 0
    failed = 0
    successful_latencies = []
    while time.monotonic() < deadline:
        started = time.monotonic()
        try:
            with urlopen(URL, timeout=REQUEST_TIMEOUT_SECONDS) as response:
                response.read()
                elapsed = time.monotonic() - started
                if response.status == 200:
                    ok += 1
                    successful_latencies.append(elapsed)
                else:
                    failed += 1
        except Exception:
            failed += 1
    return ok, failed, successful_latencies

def percentile(sorted_values, p):
    if not sorted_values:
        return float("nan")
    index = max(0, math.ceil(p * len(sorted_values)) - 1)
    return sorted_values[index]

started = time.monotonic()
deadline = started + DURATION_SECONDS

with ThreadPoolExecutor(max_workers=CLIENTS) as executor:
    results = list(executor.map(lambda _: worker(deadline), range(CLIENTS)))

elapsed = time.monotonic() - started
ok = sum(result[0] for result in results)
failed = sum(result[1] for result in results)
latencies = sorted(
    duration for result in results for duration in result[2]
)

print(f"clients={CLIENTS} elapsed_s={elapsed:.2f}")
print(f"successful={ok} failed={failed}")
print(f"successful_throughput_rps={ok/elapsed:.2f}")
print(f"error_rate={failed/max(1, ok+failed)*100:.2f}%")
for p in (0.50, 0.95, 0.99):
    print(f"p{int(p*100)}_success_ms={percentile(latencies, p)*1000:.1f}")
```

Trình chạy:

- Tối đa **4 luồng client**, chỉ thực hiện request trên endpoint lab.
- Mỗi request có timeout 3 giây.
- Vòng tạo tải chạy ~20 giây, nhưng tổng thời gian có thể kéo dài hơn một chút nếu request cuối đang chờ timeout.
- Thống kê p50/p95/p99 **chỉ cho requests thành công**; lỗi timeout/HTTP failure được đếm riêng. Vì vậy phải **đọc cả error rate** thay vì chỉ xem latency của các request “sống sót”.
- Đây là **closed-loop** workload; khi server chậm, client gửi request mới chậm hơn. Nếu cần kiểm chứng chính xác offered RPS/SLO arrival-rate, dùng load generator có cơ chế open-loop được phê duyệt.
- Nếu môi trường không có Python 3 ở host, có thể dùng công cụ test HTTP khác nhưng phải giữ duration/concurrency/workload tương đương. Không yêu cầu cài thêm công cụ chỉ để hiểu nguyên lý.

### 11.5. Chạy baseline dưới tải và ghi kết quả

```bash
# Chạy tại nơi có Python 3 và có thể truy cập 127.0.0.1:18083.
python3 load.py

# Trong terminal khác, theo dõi khi load.py còn chạy:
docker stats --no-stream rl-http-api
docker logs --tail 20 rl-http-api
```

Ghi:

| Dữ liệu | Nguồn | Cần ghi nhận |
| --- | --- | --- |
| Giới hạn CPU/memory/PIDs | `docker inspect` | 1 CPU, 256 MiB, 64 PIDs |
| Container CPU/memory/PIDs trong bài tải | `docker stats` | Nhiều mẫu theo thời gian, không chỉ một mẫu |
| Successful throughput | `load.py` | Requests/giây thành công |
| p50/p95/p99 thành công | `load.py` | Latency phân phối, có bao nhiêu mẫu |
| Failures/timeout | `load.py` + app logs | Tỷ lệ, loại lỗi và thời điểm |
| CPU throttling | Cgroup `cpu.stat` nếu có | Counter delta trong thời gian tải |
| Restarts/OOM | `docker inspect` | Exit code, OOMKilled, restart count |

### 11.6. Thử cùng workload với CPU limit chặt hơn

Chỉ thao tác trên container lab bạn tạo:

```bash
docker stop rl-http-api
docker rm rl-http-api

docker run -d \
  --name rl-http-api \
  --cpus=0.5 \
  --memory=256m \
  --pids-limit=64 \
  -p 127.0.0.1:18083:8000 \
  rl-http-lab:1.0

curl --fail --silent --show-error http://127.0.0.1:18083/health

python3 load.py
```

Hai lần chạy có **cùng image, cùng client script, cùng concurrency, cùng port**, nhưng mức CPU từ 1,0 giảm còn 0,5. So sánh bảng kết quả, không chỉ nhìn một screenshot `docker stats`.

**Cần tránh kết luận máy móc:** Nếu p95 tăng và throughput giảm, CPU quota có thể đang là bottleneck; kiểm chứng thêm throttling counter và host load. Nếu kết quả hầu như không đổi, workload có thể chưa đòi CPU đủ cao, CPU không phải bottleneck hoặc các yếu tố khác chi phối. Không tự nâng giới hạn “cho chắc” khi chưa xác định tải mục tiêu.

### 11.7. Dọn đối tượng của lab

```bash
docker stop rl-http-api
docker rm rl-http-api
docker image rm rl-http-lab:1.0
```

Các lệnh chỉ nên áp dụng nếu tên/image đúng là đối tượng do bạn tạo và không có container khác đang dùng. Source `app.py`, `load.py` và `Dockerfile` trong thư mục học vẫn tồn tại; dọn chúng theo quy trình quản lý file riêng nếu không cần nữa.

## 12. Đặt limits bằng Compose và kiểm tra hiệu lực thực tế

Với ứng dụng nhiều service, Docker Compose giúp lưu giới hạn thành cấu hình được review/version-control. Một số thuộc tính áp dụng theo phiên bản Compose/Engine/cgroup; **không nên giả định chỉ cần viết YAML là limit đã enforce**.

### 12.1. Dùng service-level runtime limits trong Compose

Với hai file `app.py` và `Dockerfile` của mục 11, tạo `compose.yaml`:

```yaml
services:
  api:
    build:
      context: .
    image: rl-http-lab:1.0
    cpus: 0.5
    mem_limit: 256m
    mem_reservation: 192m
    pids_limit: 64
    ulimits:
      nofile:
        soft: 1024
        hard: 1024
    ports:
      - "127.0.0.1:18083:8000"
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=2).read()"
      interval: 10s
      timeout: 3s
      retries: 3
      start_period: 10s
```

**Đây là project lab**, không phải Compose stack cho production: chưa có logging/monitoring policy, secrets, network isolation, restart strategy, deployment topology và vulnerability scanning phù hợp.

Ý nghĩa:

- `cpus: 0.5`: mục tiêu quota tương đương 0,5 CPU trên Engine hỗ trợ.
- `mem_limit: 256m`: memory hard limit.
- `mem_reservation: 192m`: mức mềm/reservation, không thay hard cap.
- `pids_limit: 64`: giới hạn PIDs/tasks.
- `ulimits.nofile`: ràng buộc file descriptors theo process.
- `healthcheck`: thực thi request nội bộ tới `/health`, nhưng **không** thay việc load test `/work`.
- `ports`: chỉ publish trên IPv4 loopback của Docker host.

Nếu Compose/Engine phiên bản hiện tại không hỗ trợ một thuộc tính được dùng, hãy xem `docker compose version` và `docker compose config`; không tự sửa YAML rồi tuyên bố cấu hình đã có hiệu lực.

### 12.2. Build, chạy và xác minh HostConfig

```bash
docker compose version
docker compose config
docker compose up -d --build
docker compose ps
```

Lấy container ID của service `api` trên shell POSIX:

```bash
docker compose ps -q api
```

Sau đó dùng ID thực tế:

```bash
docker inspect --format \
  'memory={{.HostConfig.Memory}} nanocpus={{.HostConfig.NanoCpus}} pids={{.HostConfig.PidsLimit}}' \
  TEN_CONTAINER_ID
```

`TEN_CONTAINER_ID` phải thay bằng ID được `docker compose ps -q api` trả về. Kiểm tra trạng thái health:

```bash
docker compose ps
docker compose logs --tail 100 api
```

Để chạy lại bài tải:

```bash
python3 load.py
```

Phải thực hiện ở client có thể truy cập host binding. Khi thay cấu hình `cpus`/`mem_limit` trong Compose, áp dụng bằng workflow `docker compose up -d` để Compose cập nhật/tạo lại container khi cần; sau đó **inspect lại** chứ không coi `docker compose restart` luôn áp dụng cấu hình mới.

### 12.3. `deploy.resources`: lưu ý Compose standalone và Swarm

Bạn có thể thấy dạng khai báo:

```yaml
services:
  api:
    image: rl-http-lab:1.0
    deploy:
      resources:
        limits:
          cpus: "0.50"
          memory: 256M
        reservations:
          cpus: "0.25"
          memory: 128M
```

Cấu trúc `deploy.resources` thuộc Compose Deploy Specification và cũng xuất hiện trong workflow Swarm. **Mức độ áp dụng và ý nghĩa của limits/reservations có thể khác giữa Docker Compose phiên bản mới, Docker Engine standalone, Swarm và những implementation khác.** Không tuyên bố mọi môi trường `docker compose up` luôn áp dụng mọi trường `deploy` giống nhau; thực tế phải kiểm tra `docker compose config`, `docker inspect` và cgroup effective limits.

Đặc biệt, “reservation” trong scheduler/orchestrator có thể mang ý nghĩa đặt chỗ tài nguyên khác so với `--memory-reservation` mềm của Docker Engine. Không trộn hai semantics mà không xác minh runtime cụ thể.

### 12.4. Một service healthy chưa chắc đạt SLO khi CPU bị siết

Healthcheck thường chạy **trong cùng môi trường tài nguyên** với container. Khi CPU quota chặt:

- Healthcheck có thể chậm hoặc timeout dù công việc ngắn.
- Probe nhẹ `/health` có thể pass trong khi request `/work` bị queue lâu.
- Liveness policy quá nhạy có thể restart service liên tục, khiến tình trạng quá tải nặng thêm.
- Startup cần `start_period`/timeout phù hợp với thực tế runtime dưới giới hạn.

Cần phân biệt **liveness** (“process còn khả năng tiếp tục?”), **readiness** (“instance đã có thể nhận workload?”) và **performance SLO** (“request đúng hạn/đủ số lượng?”). Docker Compose healthcheck không tự thay thế load testing hay một hệ thống readiness routing đầy đủ.

### 12.5. Dọn đúng project học

```bash
docker compose down
```

Chỉ chạy từ đúng thư mục/project lab, không thêm `-v` nếu không chủ ý xóa named volumes. Nếu trước đó đã tạo container tên `rl-http-api` bằng `docker run`, dừng/xóa riêng nó trước khi dùng Compose vì **port 18083 có thể xung đột**.

## 13. Xử lý lỗi: ứng dụng chậm hoặc chết dưới giới hạn

Cần tách **thất bại ở container/runtime** khỏi **thất bại ở ứng dụng** và **phụ thuộc bên ngoài**. CPU usage thấp không tự loại trừ quota, I/O hoặc lock contention; ngược lại memory cao không tự chứng minh memory leak.

### 13.1. Bảng triệu chứng và nguyên nhân khả dĩ

| Triệu chứng | Nghi vấn | Bằng chứng và hướng xử lý |
| --- | --- | --- |
| `CPU%` khoảng 50%, p95 tăng khi `--cpus=0.5` | Container dùng gần hết quota, bị CPU throttling | So `cpu.stat` delta, queue, throughput ở cùng workload |
| Host còn nhiều core rảnh nhưng container chậm | Quota/cpuset riêng vẫn giới hạn container | `HostConfig.NanoCpus`, `cpu.max`, `cpu.stat` |
| CPU% thấp mà request timeout | I/O wait, network/database, lock, GC hoặc CPU sampling gây hiểu sai | Distributed tracing, dependency timing, runtime metrics |
| RAM idle thấp, OOM ở burst | Memory tăng do concurrency, native buffers, cache, GC | `memory.events`, `OOMKilled`, peak usage, logs |
| Exit 137 | SIGKILL, có thể do OOM nhưng không chắc | `.State.OOMKilled`, kernel/cgroup events, Docker events |
| Container vẫn running nhưng không nhận thêm request | PIDs/FD exhausted, worker pool/queue đầy | `pids.current`, thread count, `ulimit`, application errors |
| `Too many open files` | File descriptor limit hoặc connection leak | FD count, active connections, nofile, lifecycle |
| Memory usage tăng dù heap ổn | Native memory, mmap, page cache, thread stacks | Runtime native memory/`memory.stat` |
| Readiness/healthcheck fail khi tải cao | CPU starvation, timeout quá ngắn, app quá tải | Probe durations, logs, throttling, startup timing |
| Swap tăng nhưng không OOM | Memory pressure/reclaim gây latency | Host swap telemetry, cgroup memory stats |
| I/O chậm trong khi CPU/RAM bình thường | Storage bottleneck hoặc external dependency | I/O latency, disk fullness, distributed traces |
| Compose YAML có limits nhưng inspect khác | Chưa recreate, phiên bản/runtime không hỗ trợ hoặc sai thuộc tính | `docker compose config`, Docker version, HostConfig, cgroup |
| p95 “đẹp” nhưng error rate cao | Chỉ thống kê các request thành công | Báo failed/timeout requests và sample count |
| Kết quả benchmark biến động giữa các lần chạy | Host noise, cache/JIT, thay payload, GC | Warm-up, pin image, lặp lại trong điều kiện tương đương |
| Peak qua được nhưng phục hồi chậm | Backlog/GC/connection pool không hạ tải kịp | Đo p95, in-flight, queue depth sau khi tải giảm |

### 13.2. Quy trình chẩn đoán theo lớp

```mermaid
flowchart TD
    A["Ứng dụng lỗi dưới tải"] --> K{"Có process/container bị kill?"}
    K -->|Có| M["Kiểm tra OOMKilled, exit code,\nmemory.events, logs"]
    K -->|Không| C{"CPU throttle tăng?"}
    C -->|Có| T["Đối chiếu quota, p95,\nthroughput, queue"]
    C -->|Không| P{"PIDs/FD sát giới hạn?"}
    P -->|Có| F["Kiểm tra worker/thread pools,\nfile descriptors"]
    P -->|Không| I["Kiểm tra GC, locks,\nI/O, upstream, network"]
    M --> S["So với SLO + workload"]
    T --> S
    F --> S
    I --> S
    S --> R["Thay một biến, chạy lại test"]
```

**Bước 1:** Xác minh image, container, Docker daemon, limits được yêu cầu và cấu hình thật bằng `docker inspect`. **Bước 2:** So thời điểm load với latency/errors và trạng thái container, tránh dùng snapshot không liên quan. **Bước 3:** Kiểm tra cgroup counters để tìm throttling/OOM/PIDs. **Bước 4:** Đọc logs/traces và dependency telemetry. **Bước 5:** Thay **một biến** (quota, concurrency, queue size...) rồi lặp lại.

Một lỗi có thể do **nhiều giới hạn tương tác**: CPU thấp → requests chờ lâu → in-flight nhiều → memory tăng → GC tăng → CPU thêm căng. Không ép mọi triệu chứng vào một nguyên nhân duy nhất.

### 13.3. Những biện pháp “chữa nhanh” nên tránh

- Không tắt OOM killer với `--oom-kill-disable` trên host dùng chung hoặc chưa được cấu hình bảo vệ.
- Không chạy `--privileged` để xem counters nếu chưa có quyền/phương thức quan sát phù hợp.
- Không tăng memory/CPU vô hạn hoặc chạy stress test không giới hạn trên production.
- Không dùng restart loop để che OOM hoặc startup failure.
- Không chỉ tăng probe timeout để che SLO bị vi phạm.
- Không xóa volumes, Docker cache hoặc dữ liệu runtime nếu chưa chứng minh liên quan.
- Không bỏ qua failed requests khi công bố percentiles; p95 thành công thấp nhưng 15% timeout vẫn là kết quả kém.
- Không suy cgroup v1/v2/rootless hoạt động giống nhau chỉ từ một câu lệnh.

## 14. Chọn cấu hình và đưa bằng chứng vào release

### 14.1. Hồ sơ của một lần test

Để đánh giá có thể review và tái lập, ghi nhận:

| Nhóm | Trường thông tin |
| --- | --- |
| Artifact | Image digest, source commit, Dockerfile và phiên bản ứng dụng |
| Runtime | Docker Engine/Compose version, kernel, cgroup v1/v2, rootless/rootful |
| Host | CPU/RAM, host load, VM/container density và storage |
| Limits | CPU quota/weight/cpuset, memory/swap/reservation, PIDs, nofile và I/O |
| Workload | Client location, rate/concurrency, payload, duration, warm-up và số lần lặp |
| Kết quả | Achieved throughput, p50/p95/p99, failures, timeout, queue depth |
| Runtime signals | Throttling, peak memory, OOM, FD/PIDs, GC, block I/O |
| Lifecycle | Startup/time-to-ready, peak, recovery, restarts |
| Kết luận | Pass/fail theo SLO, phạm vi áp dụng, điều kiện/giới hạn chưa test |

Một release có thể có **cùng image digest** nhưng hiệu năng khác khi chạy trên host với giới hạn khác, external dependencies khác hoặc runtime version khác. Báo cáo phải giữ điều kiện test, không chỉ con số kết quả.

### 14.2. Bảng kết quả giả định và cách diễn giải

Dữ liệu sau **hoàn toàn minh họa**, không phải số đo từ Docker host:

| Kịch bản | CPU / memory | RPS thành công | p95 | Error rate | OOM | SLO ví dụ |
| --- | --- | ---: | ---: | ---: | --- | --- |
| A | 1 CPU / 512 MiB | 76 | 180 ms | 0% | Không | Đạt |
| B | 0,5 CPU / 512 MiB | 61 | 290 ms | 0,3% | Không | Sát ngưỡng, cần test peak |
| C | 0,25 CPU / 512 MiB | 38 | 620 ms | 3% | Không | Không đạt |
| D | 1 CPU / 128 MiB | 49 | 450 ms | 7% | Có | Không đạt |

Nếu SLO ví dụ ở mục 6 yêu cầu ít nhất 60 RPS và p95 dưới 300 ms, cấu hình C/D **không đạt**. B gần ngưỡng: không nên phê duyệt ngay nếu chưa chứng minh được headroom, burst/recovery và safety margin. Chọn mức limits là cân bằng giữa bảo vệ host, chi phí và trải nghiệm người dùng, không phải cuộc thi giảm RAM thấp nhất.

### 14.3. Ứng dụng cần degrade có kiểm soát

Ở tải vượt công suất, nên thiết kế:

1. Queue và request concurrency **có giới hạn**, không giữ backlog vô hạn trong RAM.
2. Timeout/cancellation; tránh request treo giữ thread và connection.
3. Retry có giới hạn, backoff/jitter, tránh retry storm.
4. Trả tín hiệu backpressure/HTTP 429/503 khi phù hợp, thay vì để mọi request timeout.
5. Graceful shutdown và readiness đúng khi rollout.
6. Memory headroom cho GC, native buffers, cache, logging và background work.
7. Monitoring/alerting cho p95/p99, error rate, CPU throttling, OOM, restarts.
8. Autoscaling nếu có, nhưng không giả định scale-up tức thì hoặc thay thế per-instance headroom.

Không có quy tắc bắt buộc phải trả 429/503 cho mọi overload; chọn chính sách phù hợp workload, idempotency và client contracts.

### 14.4. Host capacity và quy mô nhiều container

Tổng các cấu hình `--cpus=2` của bốn containers trên host 4 vCPU **không tạo ra 8 vCPU thật**. Khi tất cả cùng bận, chúng cạnh tranh CPU dù từng container có giới hạn riêng. Tương tự, memory limits cộng lại lớn hơn RAM host có thể gây host pressure nếu các container đồng thời đạt peak.

Cần dành headroom cho Docker Engine, kernel, filesystem cache, monitoring, networking, sidecars và batch jobs. Resource limits giảm rủi ro một workload sử dụng quá nhiều tài nguyên **được kiểm soát**, nhưng không tự bảo đảm tuyệt đối mọi tài nguyên khác của host an toàn.

### 14.5. Quy trình phê duyệt cấu hình limits

```mermaid
flowchart LR
    Build["Image đã pin digest"] --> Test["Load test với limits đề xuất"]
    Test --> Gate{"SLO + an toàn tài nguyên đạt?"}
    Gate -->|Không| Fix["Tối ưu ứng dụng\nhoặc điều chỉnh limit"]
    Fix --> Test
    Gate -->|Có| Peak["Test burst, startup, recovery"]
    Peak --> Record["Ghi metrics/evidence\nvà phê duyệt"]
    Record --> Deploy["Deploy có kiểm soát"]
    Deploy --> Watch["Giám sát p95, errors,\nthrottling/OOM"]
    Watch --> Rollback["Rollback nếu regression"]
```

Với thay đổi lớn về image, runtime, infrastructure hoặc workload, cần xác minh lại các giả định kiểm thử. Không dùng một benchmark ở laptop làm bảo chứng vô thời hạn cho production.

### 14.6. Phạm vi bảo mật của bài kiểm thử

Tạo tải không kiểm soát tới public endpoint hoặc production có thể làm gián đoạn dịch vụ. Chỉ chạy trên môi trường được cấp phép, đặt duration/concurrency/request timeout hữu hạn, có cơ chế dừng và không chạy song song trên cùng host dùng chung nếu chưa phối hợp. Không dùng `--network host` hoặc mở rộng host port chỉ để load generator “dễ kết nối hơn”.

## 15. Tình huống vận dụng, câu hỏi và checklist

### 15.1. Tình huống A — CPU 50%, p95 rất xấu

Container dùng `--cpus=0.5`, `docker stats` hiển thị CPU ~50%, p95 tăng từ 120 ms lên 800 ms và `nr_throttled` tăng nhanh.

**Câu hỏi:** Tại sao “còn 50% CPU” là kết luận sai? Làm sao so cùng workload với `--cpus=1.0`, thu thập counter delta và kiểm tra throughput/queue để xác nhận bottleneck?

### 15.2. Tình huống B — RAM idle thấp nhưng OOM ở peak

Java API dùng 90 MiB RAM khi idle, được đặt `--memory=128m`. Khi concurrency tăng, container exit 137 với `OOMKilled=true`.

**Câu hỏi:** Heap, direct buffers, thread stacks, native memory và GC ảnh hưởng thế nào? Bạn sẽ chọn memory limit/headroom dựa trên workload peak ra sao, thay vì đơn giản nhìn idle RSS?

### 15.3. Tình huống C — Container vẫn running nhưng không tạo thêm threads

Log báo `Resource temporarily unavailable`. RAM/CPU còn dư, nhưng `pids.current` gần `pids.max`.

**Câu hỏi:** Giới hạn nào có thể gây lỗi? Nên kiểm tra process/thread pool và concurrency thế nào? Tăng memory có giải quyết trực tiếp không?

### 15.4. Tình huống D — p95 thấp nhưng error rate 15%

Load test báo p95 latency thành công 180 ms, song 15% requests bị timeout.

**Câu hỏi:** Có thể khẳng định SLO đạt chưa? Phân biệt successful throughput, offered load, latency samples và failures. Khi nào cần phép thử open-loop thay vì closed-loop?

### 15.5. Tình huống E — Compose YAML có limits nhưng cgroup khác

Một service có `deploy.resources.limits.memory`. Sau `docker compose up`, số liệu `docker inspect` không giống kỳ vọng.

**Câu hỏi:** Cần kiểm tra Compose version, standalone/Swarm semantics, container đã được recreate và effective cgroup như thế nào? Vì sao chỉ đọc YAML chưa chứng minh limits được enforce?

### 15.6. Tình huống F — CPU limit làm startup healthcheck lỗi

App bị giới hạn `--cpus=0.25`, cần 45 giây startup. Healthcheck timeout ở giây thứ 10 và service bị restart liên tục.

**Câu hỏi:** Cách đo time-to-ready, `start_period`, timeout và giới hạn CPU nào phù hợp? Vì sao tăng timeout có thể cần nhưng không thay thế performance test khi đã ready?

### 15.7. Tình huống G — CPU/RAM thấp nhưng I/O chậm

App ghi vào network volume, truy cập database từ xa; p99 tăng mà Docker CPU/RAM gần như bình thường.

**Câu hỏi:** Hãy liệt kê các metric I/O, tracing, dependency latency, connection pool, timeout và cách tách bottleneck host container khỏi dịch vụ ngoài.

### 15.8. Câu hỏi tự kiểm tra

1. Vì sao idle metrics không đủ để đặt CPU/memory limits?
2. `--cpus` và `--cpu-shares` khác nhau như thế nào?
3. CPU throttling có thể làm p95 tăng ngay cả khi host còn core rảnh không?
4. `nr_throttled`/`throttled_usec` dùng để kiểm tra điều gì?
5. Vì sao cần lấy hiệu số counter trước/sau tải?
6. `--memory` và `--memory-reservation` khác nhau ở điểm nào?
7. Khi `--memory-swap` bằng `--memory` thường có ý nghĩa gì?
8. `ExitCode=137` có đủ kết luận OOM không? Cần kiểm tra gì thêm?
9. Vì sao `OOMKilled=false` không loại trừ mọi memory-related failures?
10. PIDs limit có áp dụng với threads hay chỉ số container instances?
11. Lỗi `Too many open files` liên quan tới tài nguyên nào?
12. Offered load và achieved throughput khác nhau ra sao?
13. Vì sao phải báo cả error rate khi p95 chỉ tính successful requests?
14. Closed-loop load generator có thể che overload ở arrival-rate cố định như thế nào?
15. Vì sao cần warm-up, startup, peak và recovery?
16. Docker `stats`, `inspect` và cgroup counters có ba vai trò nào?
17. Healthcheck `/health` pass có chứng minh `/work` đạt SLO không?
18. Vì sao Compose `deploy.resources` không nên được giả định có semantics giống nhau ở mọi implementation?
19. Có nên chỉ tăng `--restart` để xử lý OOM loop không?
20. Làm sao chọn limits đủ bảo vệ host mà vẫn đạt SLO?
21. Khi nào nên giới hạn queue, retry và concurrency trước khi tăng thêm tài nguyên?
22. Vì sao phải kiểm tra giới hạn cả ở cold start và các đợt traffic burst?

### 15.9. Checklist kiểm thử ứng dụng dưới giới hạn

- [ ] Image digest, source commit, Dockerfile và runtime config được xác nhận.
- [ ] Docker context, host CPU/RAM, Engine/kernel/cgroup version được ghi lại.
- [ ] CPU, memory/swap, PIDs, FD và I/O limits được khai báo hoặc nêu lý do loại trừ.
- [ ] Đã kiểm tra effective limits bằng `docker inspect`/cgroup phù hợp.
- [ ] Có số đo idle làm tham chiếu, nhưng không dùng idle làm kết luận cuối.
- [ ] Load generator có duration/concurrency/timeout hữu hạn, môi trường được cấp phép.
- [ ] Có tải mục tiêu, burst, cold startup và recovery.
- [ ] Có successful throughput, p50/p95/p99, errors và timeouts.
- [ ] Không loại failed requests khỏi đánh giá SLO mà không công bố rõ.
- [ ] Có CPU throttle counters và memory/OOM signals theo thời gian.
- [ ] Kiểm tra PIDs/FD/worker count khi ứng dụng có nhiều concurrency.
- [ ] Có I/O và dependency tracing khi CPU/RAM không giải thích được độ trễ.
- [ ] Có readiness/healthcheck và phép thử sau khi giảm tải.
- [ ] Các cấu hình được so ở cùng workload và lặp lại để ước lượng biến thiên.
- [ ] Báo cáo pass/fail theo SLO, host headroom và lý do chọn limit.
- [ ] Có monitoring, alert, rollback và chính sách kiểm thử lại khi workload thay đổi.

**Ghi nhớ:** Container sử dụng ít CPU/RAM khi **nhàn rỗi** không chứng minh nó sẽ đáp ứng tốt dưới **CPU quota, memory cap, PIDs/FD limits hoặc áp lực I/O**. Muốn chọn giới hạn an toàn, cần tạo tải **có kiểm soát**, theo dõi **p95/p99 latency, throughput, lỗi, CPU throttling, OOM, readiness và recovery**, rồi so với SLO. `docker stats`/`docker inspect`/cgroup cho biết **tài nguyên và giới hạn**, còn ứng dụng có **phục vụ đúng khi chịu tải** hay không phải được kiểm chứng bằng kết quả workload thực tế.

