# Ứng dụng chậm do CPU, I/O, mạng hoặc môi trường máy ảo

Một API Java chạy bình thường trên máy phát triển nhưng khi đặt vào Docker Compose lại có độ trễ p95 tăng từ vài chục lên vài trăm mili giây. Nhóm nghi Docker bridge network nên đổi sang `network_mode: host`; kết quả gần như không đổi. Sau đó họ tăng memory limit, nhưng triệu chứng vẫn còn. Cuối cùng, việc đo đạc cho thấy CPU của container bị **throttling** do giới hạn 0,5 CPU trong khi Java có nhiều worker threads và thời gian chờ hàng đợi tăng mạnh. Ở một dự án khác, CPU gần như rảnh nhưng mỗi lần chạy tests có hàng nghìn file nhỏ trên bind mount giữa Windows/macOS và Linux VM thì thời gian tăng nhiều lần.

“Chạy trong container chậm hơn” không phải là **một** nguyên nhân kỹ thuật. Thời gian đáp ứng có thể bị chi phối bởi **CPU scheduling**, **bộ nhớ/swap**, **I/O của filesystem**, **DNS/TCP/TLS**, **database phụ thuộc**, **limits của cgroup**, hoặc **tầng ảo hóa** nơi Docker Engine thật sự chạy. Các tác động còn có thể kết hợp với nhau: CPU throttle làm ứng dụng xử lý request chậm, kéo dài thời gian giữ connection; hàng đợi tăng khiến database/ingress timeout và người dùng chỉ nhìn thấy HTTP 503.

Bài học thuộc chương **Sự cố và chẩn đoán** trong module Docker, tập trung vào cách **đo trước khi sửa**, phân biệt triệu chứng trên container với nguyên nhân ở host/VM, đối chiếu logs–metrics–runtime config theo cùng khoảng thời gian, và thử các thay đổi nhỏ có thể đảo ngược thay vì mở rộng quyền hoặc tăng tài nguyên vô hạn.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **latency**, **throughput**, **concurrency**, **CPU utilization**, **saturation**, **I/O wait**, **network RTT** và **error rate**.
2. Xác định đúng Docker daemon host, Compose project, service/container ID, VM/backend và failure domain trước khi đo.
3. Đọc `docker stats`, `docker inspect`, cgroup CPU/memory indicators, `docker events`, app logs và host metrics, biết giới hạn của từng số đo.
4. Chẩn đoán CPU quá tải, CPU **quota throttling**, CPU contention, CPU steal trong VM và cấu hình nhiều worker threads không tương xứng.
5. Phân biệt memory pressure, OOM, swap, page cache, filesystem I/O, overlay writable layer, named volume và bind mount.
6. Tách vấn đề **DNS lookup**, **TCP connect**, **TLS handshake**, **server processing** và **download/transfer** trên đường đi client → container → dependency.
7. Hiểu tác động của Docker Desktop, WSL 2, Linux VM, shared file mounts, disk-image size, VPN/proxy và remote Docker context.
8. Thực hành các phép đo CPU, I/O và Docker DNS/HTTP với container Python ngắn hạn, giới hạn tài nguyên và không mở cổng ra host.
9. Xây bảng giả thuyết/đối chứng, ưu tiên thay đổi an toàn và xác minh kết quả qua p95/p99 cùng throughput/error rate.

## 1. Chậm là chỉ số nào đang xấu đi?

Trước khi chạy `docker stats`, cần xác định “chậm” theo **đường đi nghiệp vụ**:

- **Latency**: thời gian một request/job hoàn tất, đo từ phía client hay server; p50 khác p95/p99.
- **Throughput**: số request/giây, messages/giây hoặc MB/giây hoàn tất.
- **Concurrency**: số request/worker đang xử lý cùng lúc.
- **Saturation**: hàng đợi, số threads chờ CPU/lock, I/O outstanding, connection pool chờ.
- **Error rate**: timeouts, 429, 500, 502/503, OOM, connection resets.
- **Resource utilization**: CPU/memory/disk/network đang sử dụng bao nhiêu trong giới hạn nào.

Một endpoint trả `200` trong 20 ms khi không có tải, nhưng p99 vượt 5 giây ở 500 RPS có thể là **bottleneck chỉ xuất hiện dưới cạnh tranh tài nguyên**, không phải đường mạng cố định bị chậm.

### RED và USE: hai góc nhìn bổ sung

| Khung | Những gì nên đo | Giúp trả lời |
| --- | --- | --- |
| **RED** (Rate, Errors, Duration) | Request rate, error rate, latency distribution | Người dùng bị ảnh hưởng như thế nào? |
| **USE** (Utilization, Saturation, Errors) | CPU usage/throttle, queue length, disk wait, network drops | Tài nguyên nào đang quá tải hoặc lỗi? |
| **Dependency tracing** | Thời gian gọi DB, cache, queue, HTTP downstream | Chậm là xử lý local hay chờ dịch vụ khác? |
| **Release/config timeline** | Image ID, Compose config, resource limits, deploy timestamp | Có thay đổi trùng mốc thời gian không? |

**Không tối ưu theo một số đo đơn lẻ.** Tăng CPU percentage chưa chắc xấu: khi throughput tăng mà latency giữ ổn, CPU dùng nhiều hơn có thể là bình thường. Ngược lại, CPU thấp không chứng minh app khỏe nếu mọi worker đang chờ network hoặc disk.

### Thời gian phản hồi có nhiều thành phần

```mermaid
flowchart LR
    C["Client"] --> DNS["DNS lookup"]
    DNS --> TCP["TCP connect / TLS"]
    TCP --> Q["Gateway và request queue"]
    Q --> CPU["App CPU/locks"]
    CPU --> DEP["DB/cache/network dependency"]
    DEP --> IO["Disk/storage I/O"]
    IO --> RESP["Serialize + response transfer"]
```

Đây là mô hình phân tích, không có nghĩa mọi request đều lần lượt đi qua tất cả bước. Một lần truy vấn có thể mất 2 ms CPU nhưng chờ 400 ms DB lock. Nếu tăng CPU quota khi nút cổ chai là DB lock, latency không nhất thiết giảm.

## 2. Phải có đường chuẩn và thử nghiệm so sánh công bằng

Kết luận “Docker chậm hơn native” chỉ có ý nghĩa khi điều kiện kiểm tra tương đương:

| Biến cần cố định hoặc ghi rõ | Ví dụ |
| --- | --- |
| Code/artifact | Cùng commit, image ID/digest, JDK/Node/Python runtime |
| Data/schema | Cùng dữ liệu, kích thước, phân bố và trạng thái warm/cold cache |
| Load | Cùng RPS, concurrency, request mix và test duration |
| Host hardware | CPU generation, số logical CPUs, RAM, storage backend |
| Cgroup/VM budgets | CPU/memory limits, cpuset, Docker Desktop VM budget |
| Network | Same network path, DNS, VPN/proxy, TLS, location of DB |
| Volumes | Named volume trên Linux VM hay bind mount host shared filesystem |
| Dependency state | DB pool size, indexes, queue depth, rate limiting |
| Telemetry | Cùng cửa sổ đo, thời gian đồng bộ, p95/p99, lỗi |

Một test “native trên SSD Linux” so với “Docker Desktop đọc 100 nghìn file qua Windows bind mount” **không cô lập ảnh hưởng của container**: storage topology khác nhau.

### Tách cold start và steady state

- Lần đầu pull/build image: chứa chi phí registry, build, cache; không nên tính chung với latency HTTP steady state.
- Container startup: tạo process, load runtime, migration/warmup/JIT.
- Request steady state: sau warmup, có cùng input và concurrency.
- Cold filesystem cache vs warm page cache: lần đầu scan file có thể khác nhiều.
- DNS cache, TLS connection reuse và HTTP keep-alive làm khác kết quả đo.

**Đừng xóa Docker cache/volume ở host production chỉ để tạo “cold test”.** Dùng môi trường staging/cô lập và kiểm soát dữ liệu.

## 3. Quy trình an toàn: thu trạng thái trước khi tối ưu

Trước bất kỳ thay đổi nào như tăng `cpus`, mount lại dữ liệu, sửa `network_mode` hoặc restart daemon:

1. Ghi incident ID, giờ bắt đầu, request/client bị ảnh hưởng, p95/p99/throughput/error.
2. Xác định **Docker context/daemon** và các service containers liên quan.
3. Ghi resource limits, image ID, ports, networks, mounts, health, exit/OOM.
4. Thu logs/events/host metrics **cùng một khoảng thời gian**.
5. Chọn một giả thuyết có dự đoán quan sát rõ ràng.
6. Thử thay đổi nhỏ nhất trong staging hoặc canary có kiểm soát.
7. Đo lại cùng tải và cùng thước đo; giữ/rollback theo bằng chứng.

Các lệnh `docker system prune`, `down -v`, `chmod -R 777`, `--privileged`, tắt seccomp hoặc restart Docker daemon **không phải bước chẩn đoán performance mặc định**.

### Trường hợp phải ưu tiên giảm tác động

Nếu database sắp hết dung lượng, service gây bão request hoặc có nguy cơ hỏng dữ liệu, cần containment theo runbook ngay, đồng thời bảo toàn tối thiểu logs/metrics. “Đo trước” không có nghĩa để hệ thống tiếp tục gây hại chỉ để lấy một benchmark đẹp.

## 4. Xác định Docker context, host và tầng máy ảo

Trên máy CLI:

```bash
docker context show
docker context ls
docker version
docker info --format 'daemon={{.Name}} os={{.OperatingSystem}} cpus={{.NCPU}} mem_bytes={{.MemTotal}}'
docker compose version
```

Đọc kết quả:

- `Client` và `Server` trong `docker version` có thể thuộc **hai máy khác nhau**.
- `docker info .NCPU` thể hiện CPU daemon/VM nhìn thấy, **không nhất thiết** là số lõi vật lý của laptop.
- `docker context show` chỉ ra context đang chọn; environment `DOCKER_HOST`/`DOCKER_CONTEXT` hoặc flag có thể ảnh hưởng endpoint thực tế.
- `df -h`, `uname -r` và `top` chạy trên laptop **không phải metrics của remote daemon host**.
- Với Docker Desktop, Linux containers hoạt động trong backend Linux/VM; host filesystem có thể được chia sẻ qua một lớp dịch file.

### Vẽ vị trí thực sự của workload

```mermaid
flowchart TB
    CLI["CLI trên laptop"] -->|"context/Engine API"| D["Docker daemon"]
    D --> C["Container/cgroup"]
    D --> V["Named volumes/image store"]
    H["Máy host Linux hoặc VM/backend Docker Desktop"] --> D
    H --> K["Kernel, disk, RAM, NIC"]
    L["Windows/macOS host filesystem"] -. "File sharing/bind mount khi dùng Desktop" .-> C
    N["DB/remote API"] <-->|"TCP, DNS, VPN/overlay nếu có"| C
```

**Một bottleneck có thể nằm ngoài container**: VM bị giới hạn memory/CPU, disk image gần đầy, VPN thêm latency, host storage queue dài hoặc database bị khóa. Vì vậy `docker stats` là điểm bắt đầu, không phải toàn bộ câu trả lời.

## 5. Bộ lệnh snapshot ban đầu: ít rủi ro, có thời điểm

Với project Compose đúng thư mục/context:

```bash
docker compose ls
docker compose config --services
docker compose ps --all
docker compose ps -q api

docker stats --no-stream
docker system df -v
```

Với **container ID cụ thể** từ kết quả `ps`:

```bash
docker inspect CONTAINER_ID \
  --format 'id={{.Id}} image={{.Image}} state={{.State.Status}} oom={{.State.OOMKilled}}'

docker inspect CONTAINER_ID \
  --format 'nano_cpus={{.HostConfig.NanoCpus}} quota={{.HostConfig.CpuQuota}} period={{.HostConfig.CpuPeriod}} mem_bytes={{.HostConfig.Memory}}'

docker inspect CONTAINER_ID \
  --format 'mounts={{json .Mounts}} networks={{json .NetworkSettings.Networks}}'
```

Đồng thời xem:

```bash
docker compose logs --timestamps --since '30m' --tail 150 api
docker events --since '30m' --until '1s' --filter 'container=CONTAINER_ID'
```

**Lưu ý shell:** dấu `\` nối dòng theo Bash/Linux/WSL/macOS, không phải PowerShell. Trên PowerShell chạy một dòng hoặc dùng cú pháp nối dòng PowerShell. `docker stats` cần Engine hoạt động; phần host metrics phải được thu **trên daemon host hoặc qua nền tảng monitoring**.

### Không thu tràn secrets

`docker compose config`, `docker inspect` đầy đủ, `env` hoặc log ứng dụng có thể tiết lộ password/token/hostname nội bộ. Khi ghi incident ticket, chọn trường cần thiết, che dữ liệu nhạy cảm và lưu bản gốc ở nơi kiểm soát quyền.

## 6. CPU: thời gian xử lý, saturation và scheduler contention

CPU bottleneck thường bộc lộ khi latency tăng theo concurrency và CPU utilization gần giới hạn **trong đúng cgroup container hoặc host**. Tuy nhiên, cần phân biệt:

- **CPU-bound:** thực thi bytecode, nén, mã hóa, JSON serialization, GC, thuật toán, xử lý ảnh.
- **CPU throttled:** workload muốn dùng thêm CPU nhưng bị giới hạn bởi quota, nên phải chờ kỳ CFS tiếp theo.
- **CPU contended:** nhiều process/VM/cgroup tranh cùng CPU host, scheduler phải chia thời gian.
- **Không CPU-bound:** nhiều threads ngủ chờ DB/network/lock/disk dù response chậm.
- **CPU single-thread bottleneck:** một worker đã dùng trọn một logical CPU, nhưng tổng CPU trên host nhiều lõi trông còn thấp.
- **VM CPU steal/ready:** hypervisor không cấp đủ thời gian chạy CPU cho VM dù workload sẵn sàng.

### Đọc `docker stats` đúng cách

```bash
docker stats --no-stream CONTAINER_ID
```

Các cột thường gồm `CPU %`, `MEM USAGE / LIMIT`, `MEM %`, `NET I/O`, `BLOCK I/O`, `PIDS`. Chúng là **snapshot hoặc giá trị tích lũy tùy cột**, không phải cùng một đơn vị tốc độ.

**CPU% có thể vượt 100%** trên container dùng nhiều logical CPUs; trong cách hiển thị Docker điển hình, khoảng 100% tương ứng với một logical CPU được sử dụng đầy đủ. Đừng hiểu 150% là Docker tính sai hoặc CPU host sử dụng 150% tổng năng lực.

Mặt khác, một container giới hạn 0,5 CPU có thể thấy CPU% quanh 50% khi chạy hết quota và **đang bị throttle nghiêm trọng**. Nó không “còn 50% CPU chưa dùng” theo nghĩa có thể tăng tải.

### Phân biệt demand và throughput

```text
CPU demand tăng
    |
    +--> Quota/CPU capacity còn đủ --> throughput tăng, latency có thể ổn
    |
    +--> Quota chạm giới hạn -------> throttle/queue tăng
                                      |
                                      +--> p95/p99 latency tăng
                                      +--> timeout/error nếu hàng đợi dài
```

Chỉ tăng `cpus` khi đã chứng minh CPU quota/capacity là nút nghẽn và host/VM còn headroom phù hợp; nếu bottleneck ở DB, tăng CPU không giải quyết.

## 7. CPU limits: quota, weight, cpuset không giống nhau

Docker Engine có các cơ chế CPU runtime với ý nghĩa khác nhau:

| Cơ chế | Ví dụ | Vai trò | Bẫy |
| --- | --- | --- | --- |
| CPU quota qua `--cpus` | `--cpus=0.5` | Giới hạn mức CPU time gần bằng nửa logical CPU trung bình | Có thể gây periodic throttling và tăng tail latency |
| `--cpu-period` + `--cpu-quota` | Quota/period theo microseconds | Cấu hình quota chính xác hơn | Cần hiểu tính tương đương quota, version/cgroup |
| CPU weight/shares | `--cpu-shares` | **Tỷ trọng tương đối khi cạnh tranh**, không nhất thiết là hard cap | Host rảnh có thể dùng nhiều hơn “share” |
| CPU affinity/cpuset | `--cpuset-cpus="0,1"` | Giới hạn CPU IDs được phép chạy | Ít CPU được phép + busy host gây contention |
| Host/VM CPU count | Docker Desktop CPU budget | Giới hạn tổng CPU mà daemon/VM nhìn thấy | Container limit lớn không vượt trần VM |
| Application workers | Worker count/thread pool/JIT | Số tasks đang sử dụng/quanh CPU | Quá nhiều worker tăng context switching và queue |

Ví dụ giới hạn CPU/memory theo Docker CLI:

```bash
docker run --rm --cpus=0.5 --memory=256m \
  --pids-limit=64 --network none python:3.12-alpine \
  python -c 'print("hello")'
```

Đây là ví dụ tạo **container thử nghiệm**; không chạy trên host dùng chung chưa có quyền. Các flags giới hạn áp dụng lên container này, không thay các containers đang chạy.

### Với Compose local

```yaml
services:
  api:
    image: example/api:1.0
    cpus: "0.50"
    mem_limit: 512m
    pids_limit: 128
```

Mẫu chỉ minh họa cú pháp; image `example/api:1.0` là placeholder. Kiểm tra phiên bản Compose/Engine và backend, sau khi triển khai phải **inspect actual container limits**, không mặc định mọi platform thực thi mọi trường `deploy.resources` giống nhau.

Nếu thay `cpus`/`mem_limit` trong Compose, một `docker compose restart` **không bảo đảm áp dụng config mới**; cần triển khai/recreate thích hợp bằng `up` sau khi đánh giá tác động.

## 8. CPU throttling trên cgroup: bằng chứng mạnh hơn CPU%

Trong cgroup v2 của Linux, tệp `cpu.stat` thường có các counters như:

```text
usage_usec ...
user_usec ...
system_usec ...
nr_periods ...
nr_throttled ...
throttled_usec ...
```

Các trường phụ thuộc kernel, controller, môi trường và thời điểm đọc. `nr_throttled` đếm số scheduling periods bị throttle, `throttled_usec` phản ánh thời gian throttled tính bằng microseconds theo cơ chế kernel. Đừng so giá trị tích lũy từ hai containers uptime khác nhau mà không chuyển thành **delta cùng một cửa sổ**.

### Quan sát trong container khi được cho phép

```bash
docker exec CONTAINER_ID cat /sys/fs/cgroup/cpu.stat
docker exec CONTAINER_ID cat /sys/fs/cgroup/cpu.max
```

Trên cgroup v2, `cpu.max` thường có dạng:

```text
50000 100000
```

tương ứng quota 50.000 microseconds trong period 100.000 microseconds, tức xấp xỉ **0,5 CPU**. Giá trị `max 100000` thường biểu thị không giới hạn quota qua controller ở cấp đó; vẫn có thể bị giới hạn bởi cgroup cha hoặc host/VM.

**Điều kiện:** image có `cat`, container đang chạy, cgroup filesystem được mount/cho phép đọc và Docker/kernel dùng cgroup v2. Cgroup v1 có hierarchy và tệp `cpu.stat`/`cpu.cfs_quota_us` khác. `docker exec` tạo process trong container; không phải thao tác hoàn toàn vô tác động. Với môi trường bị hạn chế, dùng host/container monitoring exporter đã cấp quyền.

### Cách diễn giải đúng

- CPU% tiến gần quota **cộng** `nr_throttled`/`throttled_usec` tăng nhanh và p99 xấu đi → giả thuyết throttling có cơ sở.
- CPU% thấp nhưng p99 xấu, counters throttle không tăng → tìm I/O, locks, dependencies hoặc single-thread bottleneck.
- Host CPU bận và CPU container chưa đạt quota → có thể có contention hoặc limits của parent/VM.
- CPU cao nhưng throughput không tăng → profile code, GC/serialization, synchronization và excessive retries.

**Không coi mọi delta throttling > 0 là sự cố.** Cần xem tần suất, duration, latency và SLO khi tải thực tế tương ứng.

## 9. CPU phía host/VM: load average, run queue và steal time

`docker stats` không thay thế metrics của **host scheduler**. Trên Linux daemon host được cấp quyền, một số lệnh quan sát thường có sẵn:

```bash
uptime
top
cat /proc/loadavg
cat /proc/pressure/cpu
```

`/proc/pressure/cpu` (PSI) cần kernel có hỗ trợ; không phải mọi hệ thống đều có. Những công cụ như `mpstat`/`pidstat` cần package `sysstat` và có thể không được cài mặc định.

### Đọc `load average` đúng hơn

Load average Linux thường tính số tasks runnable hoặc uninterruptible I/O wait theo thuật toán kernel; nó **không phải phần trăm CPU**. Giá trị 4 không có cùng ý nghĩa trên host 2 CPUs và host 64 CPUs. Trong VM, chỉ số còn phải so với số logical CPUs được cấp cho VM.

### Khi host là máy ảo

- **CPU steal time** (một số nền tảng Linux thể hiện ở `top`/`mpstat`) có thể cho thấy hypervisor giữ thời gian CPU mà guest VM muốn chạy.
- VM có 2 vCPUs dù máy vật lý có 16 cores không cho container tự sử dụng 16 cores.
- Các VMs khác trên cùng hypervisor có thể tạo contention mà `docker stats` bên trong VM không thể thấy đầy đủ.
- Một ứng dụng single-thread có thể bị giới hạn tốc độ một vCPU, dù nhiều vCPU còn rảnh.
- CPU frequency scaling/thermal throttling trên laptop làm kết quả benchmark biến động.

**Không suy rằng Docker Engine hoặc network bridge có overhead lớn chỉ vì `docker stats` báo CPU thấp.** Cần metrics host/VM (steal/ready/pressure), profile ứng dụng và các thí nghiệm đối chứng.

## 10. Bộ nhớ: chậm trước khi OOM

Memory pressure không phải lúc nào cũng kết thúc bằng `OOMKilled=true`. Một ứng dụng có thể chậm do:

- Garbage collection liên tục khi heap gần đầy.
- OS reclaim page cache mạnh, khiến file I/O phải đọc lại từ disk.
- Swap/thrashing (nếu cấu hình cho phép) làm nhiều lần truy cập memory trở thành disk I/O.
- Major page faults hoặc memory cgroup pressure.
- Application alloc/free nhiều, memory fragmentation, thread stack hoặc native allocations.
- Host/VM memory pressure từ workloads khác.
- OOM/restart loop gây cold starts và cache warmup liên tục.

### Quan sát memory theo lớp

```bash
docker stats --no-stream CONTAINER_ID

docker inspect CONTAINER_ID \
  --format 'memory_bytes={{.HostConfig.Memory}} swap_bytes={{.HostConfig.MemorySwap}} oom={{.State.OOMKilled}}'
```

Trong cgroup v2, nếu được phép:

```bash
docker exec CONTAINER_ID cat /sys/fs/cgroup/memory.current
docker exec CONTAINER_ID cat /sys/fs/cgroup/memory.max
docker exec CONTAINER_ID cat /sys/fs/cgroup/memory.events
```

`memory.events` có thể có các counters `low`, `high`, `max`, `oom`, `oom_kill` tùy kernel. Số đếm `oom_kill` tăng là evidence hữu ích, nhưng cần so delta và context. `memory.max` có giá trị `max` khi không có limit ở tầng đó.

### Đừng coi `MEM USAGE` là toàn bộ bộ nhớ ứng dụng

Docker CLI có thể trừ một phần cache khi trình bày memory usage, trong khi kernel/cgroup `memory.current` bao gồm những thành phần theo accounting khác. Runtime heap metrics, RSS và page cache không hoàn toàn giống nhau. Với Java, Node hay Go, nên đo **heap, native memory, GC pauses và memory cgroup** cùng lúc.

### Điều chỉnh memory không chỉ tăng limit

- Nếu memory limit quá thấp so với working set, cần chọn mức hợp lý theo load và host headroom.
- Nếu leak, tăng limit chỉ trì hoãn lỗi.
- Nếu app quá nhiều concurrent requests, giảm concurrency hoặc nâng tối ưu memory allocations.
- Nếu host Desktop VM nhỏ, tăng container memory limit lớn hơn VM budget **không tạo thêm RAM**.
- Nếu cache nằm trên volume/FS chậm, “OOM” và “I/O” có thể là hai triệu chứng của một áp lực tài nguyên chung.

## 11. I/O: một request có thể dành hầu hết thời gian chờ disk

Khi CPU thấp mà latency cao, một giả thuyết quan trọng là **storage I/O hoặc filesystem metadata**. Có nhiều kiểu tải khác nhau:

- **Sequential throughput:** đọc/ghi file lớn liên tục, tính MB/s.
- **Random IOPS:** nhiều lần truy cập nhỏ, ví dụ database B-tree.
- **Latency của `fsync`:** thời gian đồng bộ dữ liệu/metadata theo ngữ nghĩa backend.
- **Metadata operations:** `stat/open/rename/unlink/readdir` hàng chục nghìn file nhỏ.
- **Concurrent I/O queue:** nhiều writer/readers tạo hàng đợi đĩa.
- **Remote storage:** network filesystem, object storage hoặc remote volume plugin.
- **Database transaction locking:** đợi lock/commit không đơn thuần là disk throughput.

Một đĩa đạt throughput MB/s cao vẫn có thể khiến ứng dụng chậm nếu p99 write latency quá lớn. Ngược lại `docker stats BLOCK I/O` tăng không nhất thiết đồng nghĩa mọi request chậm vì metric này thường là **bytes I/O tích lũy** theo cách Engine thống kê, không phải trực tiếp latency hay disk utilization.

### Đừng chỉ nhìn dung lượng

`df -h` và `docker system df -v` hữu ích để phát hiện gần đầy, nhưng không nói rõ IOPS/await latency. `df -i` giúp phát hiện hết inode khi thao tác tạo file mới báo `No space left on device`.

## 12. Overlay writable layer, volume, bind mount và tmpfs

Các loại storage mount khác nhau có đặc tính và failure modes khác nhau.

| Nơi ghi | Điển hình | Performance pitfall | Data lifecycle |
| --- | --- | --- | --- |
| **Image read-only layers** | Code/binaries/dependencies | Copy-up khi sửa file từ image layer qua writable layer | Bất biến theo image |
| **Container writable layer** | Tệp tạm/artefact không được mount | Overlay copy-up, metadata, dung lượng, khó backup | Mất khi container bị xóa/recreate |
| **Named volume** | Database, uploads, caches được quản lý | Backend disk/driver, permissions và filesystem latency | Thường sống qua recreate/down không `-v` |
| **Bind mount Linux native** | Source code/dev data, cấu hình cụ thể | Host FS permissions, workload nhiều metadata I/O | Dữ liệu nằm ở daemon host |
| **Docker Desktop shared bind mount** | Source từ Windows/macOS sang Linux VM | Host/VM boundary, file metadata operations, antivirus/file watcher | Trên host filesystem được chia sẻ |
| **Tmpfs** | Tệp tạm nhỏ/ephemeral | Tốn RAM, chịu giới hạn memory, mất khi stop/removal | Không bền vững |
| **Remote/network volume** | NFS/SMB/CSI/managed storage | RTT, consistency, locking, mount recovery, throughput limits | Phụ thuộc backend/cluster |

### Overlay copy-up và tác động của thay đổi file

Nếu một file nằm trong image layer và process cần sửa file đó, storage driver như OverlayFS có thể thực hiện **copy-up** vào writable layer. Điều này có thể tốn I/O, nhất là file lớn hoặc nhiều tệp thay đổi. Cần xem workload thật: không phải mọi read của image layer đều chậm, và named volume cũng không tự nhanh hơn trong mọi trường hợp.

**Cách thiết kế:** giữ image/code bất biến; ghi persistent data vào volume/backing store phù hợp; cache/temp có path rõ ràng; tránh tự cập nhật packages hoặc ghi database vào image filesystem runtime.

### Bind mounts trên Docker Desktop là ca đặc biệt

Một source tree có nhiều file nhỏ, hot reload, `node_modules` hoặc `vendor` đặt trên shared host path có thể tạo khối lượng metadata/syscall lớn qua lớp chia sẻ filesystem. Phương án thường có hiệu quả:

- Đặt các thư mục phụ thuộc/cache tạo trong Linux filesystem/volume khi workflow cho phép.
- Dùng named volume cho dữ liệu phát sinh nhiều I/O trong container, còn bind mount chỉ phần source cần chỉnh từ IDE.
- Kiểm tra công nghệ synchronized file shares và backend của phiên bản Desktop đang dùng nếu được hỗ trợ.
- Tránh mount cả repo chứa dữ liệu không cần thiết; dùng `.dockerignore` cho build, **nhưng nhớ nó không thay đổi runtime bind mount**.
- Với WSL 2, ưu tiên thử source trong Linux filesystem của distro khi các công cụ chạy trong Linux thay vì thao tác qua `/mnt/c`, sau đó đo trước/sau.

**Không sao chép/move dữ liệu có giá trị một cách mù quáng** chỉ để benchmark; kiểm tra quyền, symlinks, file watcher, line endings và backup trước khi di chuyển.

## 13. Đo I/O ở đúng host và đúng backend

`docker stats` cung cấp cái nhìn ban đầu, nhưng để xác định queue/latency trên storage cần quan sát **host hoặc VM chạy daemon**, không chỉ file bên trong container.

Trên Linux daemon host có `sysstat`:

```bash
# Công cụ iostat có thể chưa được cài; lệnh chỉ quan sát:
iostat -xz 1 3
```

Một số trường cần hiểu (tên/định nghĩa thay đổi theo phiên bản `sysstat`):

- `r/s`, `w/s`: số read/write requests mỗi giây.
- `rkB/s`, `wkB/s` hoặc tương đương: throughput.
- `r_await`, `w_await` hoặc `await`: thời gian trung bình của I/O theo accounting của công cụ, thường gồm queueing và service time.
- `aqu-sz`: độ sâu hàng đợi trung bình theo công cụ.
- `%util`: độ bận của thiết bị theo thống kê; **không phải thước đo bão hòa tuyệt đối** trên mọi SSD/NVMe/RAID hoặc thiết bị song song.

Với kernel có PSI:

```bash
cat /proc/pressure/io
cat /proc/pressure/memory
```

`some`/`full` và các rolling averages/counters của PSI giúp nhận biết workload bị **stall** vì tài nguyên, nhưng vẫn cần so theo thời gian và workload. Không phải mọi host/kernel cung cấp PSI.

### Bước kiểm tra cùng Docker metadata

```bash
docker inspect CONTAINER_ID \
  --format 'mounts={{json .Mounts}}'

docker info --format 'storage_driver={{.Driver}} root={{.DockerRootDir}}'
docker system df -v
```

Tiếp đó xác định storage **thực**: volume driver local/NFS/SMB, Docker Desktop disk image, Linux host SSD/HDD, cloud block storage hoặc database service từ xa.

### Những phép benchmark dễ gây hiểu lầm

| Phép thử | Bẫy | Cách cải thiện |
| --- | --- | --- |
| `dd` ghi file nhỏ | Buffer/page cache khiến con số cao nhưng chưa đo durable write | Đo workload tương ứng, tách buffered write và `fsync` |
| `dd` với block lớn | Không đại diện hàng nghìn `stat/open` file nhỏ | Benchmark metadata ops hoặc test thực |
| Đọc lại cùng file ngay | Dữ liệu có thể nằm trong page cache | Ghi rõ warm/cold và không flush host cache production |
| So named volume với bind mount khác ổ | Đang so phần cứng khác, không chỉ Docker | Dùng cùng backend hoặc ghi khác biệt |
| Chạy `fio` ngoài giờ nhưng trên shared production disk | Có thể làm latency DB tăng mạnh | Chỉ benchmark ở staging/host cô lập, đặt IOPS/bandwidth limits |
| `BLOCK I/O` trong `docker stats` thấp | Có thể không bao gồm mọi đường I/O/external DB | Đo trực tiếp backend, ứng dụng và host |

**Không chạy stress I/O, `drop_caches` hay `fsck` trên máy đang phục vụ** chỉ để xác minh một giả thuyết. Đây không phải thao tác quan sát read-only.

## 14. Network latency: bóc tách DNS, connect, TLS, server và transfer

Với request HTTP(S), latency có thể phân thành:

```text
request_total
  ≈ DNS lookup
  + TCP connect
  + TLS handshake (nếu dùng HTTPS)
  + gửi request / queue / server processing
  + nhận byte đầu tiên (TTFB)
  + response transfer
```

Đây là mô hình trực giác; các giai đoạn có thể **chồng lấp** nhờ connection reuse, DNS cache, HTTP/2 multiplexing, retries hoặc proxy. Không cộng các **timestamp cộng dồn** từ `curl -w` như thể chúng là những duration riêng lẻ.

### Ví dụ đo từ một client được phép

Với một endpoint GET **đã xác nhận không ghi dữ liệu**, ví dụ readiness ở môi trường staging:

```bash
curl -sS -o /dev/null \
  -w 'dns=%{time_namelookup} connect=%{time_connect} tls=%{time_appconnect} ttfb=%{time_starttransfer} total=%{time_total} status=%{http_code}\n' \
  http://127.0.0.1:18080/ready
```

Ở ví dụ HTTP không TLS, `time_appconnect` thường bằng 0. Các mốc được `curl` báo là thời gian **cộng dồn từ đầu transfer**; để suy latency từng giai đoạn, cần lấy chênh lệch giữa những mốc thích hợp theo protocol và tránh giả định không có proxy/connection reuse.

### Đo ở nhiều điểm, không chỉ một client

| Điểm đo | Nếu chậm | Điều suy ra được |
| --- | --- | --- |
| Client ngoài → public gateway | Có | Vấn đề có thể từ DNS/CDN/TLS/VPN/ingress/app |
| Trên host Docker → published port | Có | Thu hẹp tới host network, container/app/dependency |
| Trong container → `127.0.0.1:APP_PORT` | Có | Phần app nội bộ hoặc dependency đang chậm |
| Trong container A → service B qua Docker DNS | Có | DNS/network B/CPU B hoặc backend B |
| Ứng dụng → external DB | Có | Pool, route, TLS, DB locks/I/O hoặc upstream |
| Host ↔ VM/storage backend | Có | Hypervisor, file sharing hoặc storage path |

Một phép đo nội bộ nhanh nhưng external client chậm **không tự chứng minh lỗi Docker bridge**; còn các lớp gateway, TLS, proxy, firewall, ISP, DNS và routing.

## 15. Docker networking: phân biệt service DNS và host published port

Trong user-defined bridge network, container thường có Docker embedded DNS và có thể tìm service/container được đặt tên/alias trong cùng network.

```bash
docker network ls
docker inspect CONTAINER_ID \
  --format 'networks={{json .NetworkSettings.Networks}}'

docker inspect CONTAINER_ID \
  --format 'ports={{json .NetworkSettings.Ports}}'

docker port CONTAINER_ID
```

### Những nhầm lẫn phổ biến

- `localhost` hoặc `127.0.0.1` **bên trong container** là network namespace của container, không tự trỏ tới laptop hoặc host Docker.
- Trong Compose, service `db` thường có thể được phân giải bằng tên `db` **trên network chung**; không đảm bảo nếu hai services ở các networks tách biệt.
- `EXPOSE 8080`/Compose `expose` không tự publish cổng ra host.
- `ports: ["127.0.0.1:18080:8080"]` giới hạn host binding so với `0.0.0.0:18080:8080`, và ảnh hưởng đường thử từ client bên ngoài.
- `host.docker.internal` có cơ chế hỗ trợ đặc biệt trong Docker Desktop; trên Docker Engine Linux standalone có thể cần `--add-host host.docker.internal:host-gateway` theo version/config. Không mặc định tất cả môi trường giống nhau.
- Container có DNS đúng nhưng TCP timeout vẫn có thể do service chưa listen, firewall/LSM, backend overload hoặc ứng dụng chặn.

### DNS chậm khác TCP chậm

Nếu `time_namelookup` cao:

- Kiểm tra tên hostname, DNS server/upstream resolver, proxy/VPN, search domains, IPv4/IPv6 và cache.
- Đối chiếu daemon DNS config và Compose network.
- Không sửa bừa `/etc/resolv.conf` hoặc hardcode IP production để “tối ưu” nếu không biết failover/DNS contract.

Nếu DNS nhanh nhưng connect cao:

- Kiểm tra route, security policy, host/overlay network, dropped packets, SYN retransmits và server accept queue.
- Kiểm tra endpoint thực sự có đang listening không; connect timeout không đồng nghĩa network throughput thấp.

Nếu connect nhanh nhưng TTFB cao:

- Đo app CPU, database, lock, thread pool và downstream HTTP.
- Phân tích server-side traces để tách queue time khỏi execution time.

## 16. NAT, proxy, VPN, MTU và retransmits: những biến số mạng thường bỏ sót

Docker bridge/NAT, published ports hoặc overlay có overhead nhất định; **không nên mặc định đó là nguyên nhân chính** khi chưa đo đối chứng.

Một luồng kết nối có thể qua:

```mermaid
flowchart LR
    C["Client"] --> L["CDN / LB / Firewall"]
    L --> H["Daemon host / VM"]
    H --> P["Published port / NAT/proxy"]
    P --> B["Docker bridge / veth"]
    B --> A["Container application"]
    A --> D["DNS / DB / external API"]
```

Những yếu tố cần cân nhắc:

- **VPN/proxy** thêm hops, policy, DNS server và TLS interception trong một số tổ chức.
- **MTU không tương thích** giữa bridge/overlay/VPN có thể gây fragmentation, blackhole hoặc retransmits.
- **Conntrack/NAT pressure** và ephemeral port exhaustion có thể gây lỗi kết nối khi concurrency cao.
- **TLS handshake**, DNS cache miss hoặc retry policy có thể làm p99 xấu mà bandwidth không đầy.
- **NIC drops** hoặc CPU network softirq saturation có thể tạo latency dưới tải cao.
- Một client dùng **HTTP keep-alive** khác đáng kể client mở TCP/TLS mới cho mọi request.

### Các phép đo chủ động/phụ trợ

Trên Linux daemon host, nếu công cụ có sẵn và bạn được phép:

```bash
ip -s link
ss -s
ss -ti
```

`ss` cần `iproute2` và quyền phù hợp để xem một số thông tin; không phải mọi image tối giản có các lệnh ấy. `ping`/`traceroute`/`tcpdump` có thể hữu ích nhưng có hạn chế theo ICMP/firewall/privileges; packet capture có thể chứa dữ liệu nhạy cảm và làm tăng tải. Chỉ dùng theo policy, có time/size limit và vị trí đo phù hợp.

**Không chuyển bừa sang `--network host` hoặc `--privileged`** chỉ để xem lỗi có hết. Host networking có hành vi khác giữa Linux Engine/Desktop và có tác động cách ly bảo mật.

## 17. Dịch vụ phụ thuộc: vấn đề “mạng” đôi khi là DB pool hoặc queue

Một API có thể dùng CPU rất thấp nhưng request mất 2 giây, vì mọi worker đang chờ connection từ một pool 10 connections trong khi có 200 requests đồng thời.

Các nguồn chậm tương tự:

- Database lock, slow query, missing index, replication lag.
- Connection pool saturation hoặc timeout/retry storm.
- Redis/cache misses khiến DB bị đẩy tải.
- Queue backlog/consumer concurrency thấp.
- Downstream HTTP rate limiting hoặc TLS/auth negotiation.
- DNS stale/short TTL caching không tương thích với service failover.
- File storage từ xa phải chờ network + durable write.

### Một breakdown có bằng chứng

```text
p95 request: 800 ms
  - app CPU:           15 ms
  - wait DB pool:     390 ms
  - SQL execution:    350 ms
  - serialization:     5 ms
  - network/other:    40 ms
```

Các số trên chỉ minh họa. Nếu breakdown thực tương tự, thay đổi CPU quota hay Docker overlay driver khó giúp nhiều. Cần tối ưu pool sizing, queries, DB capacity hoặc request concurrency **theo cùng phép đo**.

### Đừng tăng mọi timeout vô hạn

Tăng timeout có thể giảm một số lỗi tức thời nhưng kéo dài queue, giữ thêm connections và khiến p99 xấu hơn. Trước khi thay retry/timeout, xem **per-hop latency budgets**, idempotency, maximum concurrency và failure modes.

## 18. Docker Desktop/WSL 2/macOS: hai hệ điều hành và đường dữ liệu khác nhau

Docker Desktop chạy Linux containers trên Linux backend/VM. Vì vậy một bài toán performance có thể xuất hiện ở:

1. **Ứng dụng trong container** (CPU/heap/locks).
2. **Cgroup limits** của container.
3. **Linux VM/backend** (CPU, RAM, page cache, vdisk, networking).
4. **Windows/macOS host** (CPU contention, memory pressure, power management).
5. **File sharing** giữa host và VM.
6. **VPN/proxy/DNS** ngoài VM.
7. **Storage backend** của image/volume và free disk space.

### Windows với WSL 2 backend

Một số kiểm tra host Windows **chỉ đọc** trong PowerShell:

```powershell
wsl --status
wsl --version
docker context show
docker info
```

`wsl --version` có thể không có trên mọi phiên bản WSL/Windows. WSL distro chạy Docker Engine trực tiếp, WSL integration và Docker Desktop WSL 2 backend là những cách bố trí khác nhau; phải xác định cấu hình thực tế.

Những yếu tố thường quan trọng:

- CPU/memory budget của WSL 2/VM có thể chịu ảnh hưởng cấu hình Windows/WSL/phiên bản Desktop.
- File trong Windows path như `/mnt/c/...` khi truy cập từ Linux có đặc tính I/O khác so với file trong Linux filesystem của distro.
- Antivirus/file indexer, file watcher và source tree nhiều file nhỏ có thể làm tăng metadata latency.
- Windows host memory pressure và WSL memory reclamation có thể thay đổi page cache/GC behavior.
- Docker Desktop VM disk image hoặc filesystem backend có thể nằm trên ổ đĩa gần đầy/chậm.

### Cấu hình `.wslconfig` không phải nút “tăng tốc mọi thứ”

Trong WSL 2, các tùy chọn toàn cục VM có thể được quản lý qua tệp người dùng `%UserProfile%\.wslconfig` tùy phiên bản/kiểu cài đặt. Tuy nhiên, không tự sửa `memory`/`processors` hoặc chạy `wsl --shutdown` trên máy dùng chung chỉ để thử: thao tác ấy có thể gián đoạn các WSL distros, Docker Desktop workloads và công việc đang chạy.

Thay vào đó:

1. Đo resource usage thật ở Windows/VM và Docker Engine.
2. Xác nhận backend/phiên bản Docker Desktop.
3. So benchmark cùng code/data khi source đặt trong Linux filesystem và shared Windows path **trên môi trường test**.
4. Chỉ đổi VM budget sau khi xác định nút cổ chai và có khả năng rollback.
5. Sau thay đổi, kiểm tra lại memory, CPU, build, file watchers, network và storage.

### macOS Docker Desktop

macOS cũng dùng Linux VM/backend cho Linux containers. Docker Desktop có các cơ chế file-sharing khác nhau theo version và cấu hình; ứng dụng I/O nhiều file nhỏ, hot reload hoặc DB đặt trên host bind mount có thể chậm khác với named volume nằm trong Linux filesystem.

Không đồng nhất performance giữa Apple Silicon `arm64` và image chạy qua emulation/x86 `amd64`. Nếu image không có native arm64 variant, chi phí kiến trúc/emulation có thể ảnh hưởng build và runtime rất lớn, cần kiểm tra:

```bash
docker image inspect IMAGE_REFERENCE \
  --format 'os={{.Os}} arch={{.Architecture}}'

docker info --format 'os={{.OSType}} arch={{.Architecture}} cpus={{.NCPU}}'
```

Image target architecture, host CPU architecture và cơ chế emulation/translation phải được ghi nhận. **Đừng kết luận “Docker Desktop chậm” khi thực ra đang chạy binary sai kiến trúc.**

## 19. VM và host resource ceiling: một quota có thể nằm bên ngoài Docker container

Giả sử một host có 16 logical CPUs, nhưng Docker Desktop/backend VM được cấp 4 vCPUs. Container không thể vượt năng lực CPU VM ngay cả khi Compose cấu hình:

```yaml
services:
  api:
    image: example/api:1.0
    cpus: "8"
```

Ví dụ này chỉ để minh họa mâu thuẫn kỳ vọng, không khuyến nghị cấu hình 8 CPU cho VM 4 vCPU. Cấu hình vượt trần có thể bị từ chối, giới hạn bởi parent cgroup hoặc bị scheduler/VM khống chế theo backend; behavior cụ thể cần kiểm tra runtime.

### Hai tầng memory ceiling

```text
Host RAM / VM memory budget
        |
        +--> VM kernel + page cache + daemons
        |
        +--> Container cgroup memory.max
                 |
                 +--> App heap + native + cache + stacks
```

Nếu VM chỉ có 4 GiB RAM, cho một container `mem_limit: 8g` **không tạo thêm RAM**. Nhiều containers tổng limits có thể lớn hơn capacity, gây contention/pressure và OOM khi hoạt động đồng thời.

### Tối ưu theo đường tải chứ không chỉ cấu hình

- Với workload CPU-bound, kiểm tra vCPU budget và host contention.
- Với workload I/O-heavy, kiểm tra VM disk image, storage driver và file sharing.
- Với network-heavy, kiểm tra VPN/NAT/proxy, DNS và host networking.
- Với memory-heavy, kiểm tra GC, page cache, swap và host/VM pressure.
- Với build-heavy, kiểm tra BuildKit builder, cache strategy, context, target platform và toolchain.

## 20. Logs, metrics và traces: ba loại bằng chứng cần ghép

`docker stats` trả runtime metrics, `docker logs` trả stdout/stderr ứng dụng, còn distributed tracing/APM cho biết thời gian của từng span nếu hệ thống có instrumentation.

| Nguồn | Cung cấp | Hạn chế |
| --- | --- | --- |
| `docker stats` | CPU%, memory, NET/BLOCK I/O, PIDs | Snapshot/counters; không có p99 app latency |
| `docker inspect` | CPU/mem limits, mounts, networks, image ID, OOM/health | Metadata/config, không phải profiler |
| `docker logs --timestamps` | Stack trace, timeout messages, GC log nếu app in ra | Không phản ánh tất cả bottlenecks của host |
| `docker events` | Create/start/die/oom/health transitions | Không lưu toàn bộ lịch sử vô hạn |
| Linux `journalctl` | Daemon, containerd, kernel OOM/disk/network | Đúng host/platform, retention có thể giới hạn |
| cgroup `cpu.stat`/`memory.events` | Throttle, memory pressure/OOM counters | Cần delta, hiểu version và parent limits |
| Host `iostat`/PSI/`ss` | Disk queue/wait, resource stalls, TCP state | Không gắn trực tiếp một request với một syscall |
| APM/tracing | Breakdown request/dependencies, errors | Instrumentation có overhead/thiếu spans |
| DB/cloud metrics | Query locks, IOPS/latency, replication, storage | Backend có thể ở region/failure domain khác |

### Tạo incident timeline

```text
14:10:00Z  release version / image ID changed
14:12:00Z  incoming RPS increased
14:12:10Z  CPU throttled_usec delta increased
14:12:15Z  p99 latency + timeout rate increased
14:13:00Z  DB connection pool wait stable
14:14:00Z  canary CPU quota adjusted (approved)
14:15:00Z  p99 returned near baseline at same load
```

Timeline là giả lập. Nó minh họa bằng chứng ủng hộ CPU quota là bottleneck. Nếu DB latency và pool wait cũng tăng trước CPU throttle, phải xem quan hệ nhân quả khác.

**Luôn ghi timezone/source và container ID**: một lần recreate làm ID, health history và image metadata thay, nên so metric không gắn ID có thể gây nhầm.

## 21. Ma trận chẩn đoán nhanh theo triệu chứng

| Triệu chứng | Giả thuyết đầu tiên | Bằng chứng phân biệt |
| --- | --- | --- |
| p99 tăng khi CPU container gần `--cpus` | CPU throttling | `cpu.stat` delta, CFS quota, host headroom |
| Một core đầy, tổng CPU thấp | Single-thread hot path | Per-thread CPU/profile, worker queue |
| CPU container thấp, GC pauses tăng | Heap/memory pressure | Runtime GC metrics, cgroup memory events, host PSI |
| CPU thấp, DB request lâu | Query/lock/pool wait | SQL slow logs, lock stats, traces |
| CPU thấp, nhiều `D` state/I/O stalls | Disk/FS latency | Host `iostat`/PSI, filesystem/storage backend |
| Docker Desktop chậm khi chạy tests nhiều file nhỏ | Cross-OS bind mount metadata I/O | So source trong Linux filesystem/named volume trên test |
| HTTP TTFB cao, DNS/connect bình thường | Server queue/app/dependency | Request traces, CPU/I/O/DB |
| DNS lookup lâu | Resolver/VPN/search domain | `time_namelookup`, DNS logs/route |
| TCP connect lâu nhưng DNS nhanh | Network/firewall/server accept queue | SYN retransmits, `ss`, route, LB logs |
| TLS handshake chậm | TLS/proxy/CA/network RTT | `time_appconnect` vs `time_connect` |
| NET I/O lớn và packet drops | NIC/bridge/overlay/queue | `ip -s link`, bandwidth/network metrics |
| Cùng image nhanh Linux, chậm Apple Silicon | Architecture/emulation hoặc VM config | Image architecture, native variant, CPU vCPU |
| Mới scale replicas mà p99 xấu hơn | Shared DB/host pressure/port/pool contention | Per-replica metrics, DB pools, host limits |
| Disk gần đầy, writes chậm/lỗi | Storage pressure, inode, journald | `df -h`/`df -i`, disk wait/driver errors |
| Container OOM và restart lặp | Memory limit, leak hoặc host pressure | OOMKilled, memory.events, runtime heap |
| Build chậm nhưng app steady state nhanh | Build context/cache/platform/registry | BuildKit logs, builder driver, cache/input hashes |
| App chậm chỉ qua gateway | LB/TLS/client path | Internal vs host vs external request timings |
| App chậm chỉ ở remote daemon | Docker context/host khác, network/dependency placement | Host/VM inventory, resolved config |

### Tránh đổi nhiều thứ cùng lúc

Nếu bạn cùng lúc tăng CPU, tăng memory, đổi network mode, chuyển volume và đổi image, dù p99 tốt hơn cũng **khó biết thay đổi nào tạo hiệu quả**, đồng thời có thể mở rủi ro bảo mật/dữ liệu.

Lý tưởng: một canary, một biến điều chỉnh, lưu baseline/measurement cùng tải, tiêu chí rollback định lượng.

## 22. Sơ đồ quyết định từ latency tới tầng tài nguyên

```mermaid
flowchart TD
    A["Người dùng báo ứng dụng chậm"] --> B["Đo p95/p99, RPS, lỗi và timeline"]
    B --> C{"Chậm ở nội bộ container hay chỉ phía client?"}
    C -->|"Chỉ phía client"| D["DNS / TLS / ingress / route / VPN"]
    C -->|"Nội bộ cũng chậm"| E{"CPU gần quota hoặc throttling?"}
    E -->|"Có"| F["CPU profile, quota/VM CPU contention"]
    E -->|"Không"| G{"GC/memory pressure/OOM?"}
    G -->|"Có"| H["Heap, memory cgroup, page cache/swap"]
    G -->|"Không"| I{"I/O wait hoặc storage latency?"}
    I -->|"Có"| J["Overlay/volume/bind mount/VM disk"]
    I -->|"Không"| K["DB/queue/locks/downstream network"]
    D --> L["Kiểm tra route/host/VM và security policy"]
    F --> M["Thay đổi nhỏ có kiểm soát"]
    H --> M
    J --> M
    K --> M
    L --> M
    M --> N["Đo lại p95/p99, throughput, lỗi, data correctness"]
```

Cây quyết định chỉ là cách **ưu tiên quan sát**, không ép một lỗi vào đúng một nhánh. Trong thực tế CPU, I/O, memory và network có thể gây vòng phản hồi, cần dùng timeline và trace để tìm nút nghẽn chính.

## 23. Lab cô lập: nhìn CPU, I/O và Docker network như ba nút khác nhau

Bài lab dùng `python:3.12-alpine` và Python standard library, không yêu cầu source code repository, Dockerfile hoặc cài thêm profiler. Thí nghiệm **không dùng dữ liệu nghiệp vụ**, không mở cổng ra host, không mount Docker socket và không thay đổi daemon.

### Điều kiện bắt buộc

- Docker Engine hoặc Docker Desktop hỗ trợ Linux containers và Docker CLI có quyền tạo resources.
- Có thể pull image `python:3.12-alpine` nếu chưa được cache; lúc pull, daemon cần truy cập registry.
- Có đủ RAM và dung lượng trống cho một vài containers ngắn hạn, một volume thử và một bridge network thử.
- Không có objects đã tồn tại mang tên `perf-diag-cpu-half`, `perf-diag-cpu-one`, `perf-diag-io`, `perf-diag-web`, `perf-diag-lab-data` và `perf-diag-lab-net`. Nếu trùng, **chọn bộ tên khác**, thay nhất quán mọi lệnh; không xóa object cũ.
- Đã xác định daemon/context đúng và chỉ chạy trên môi trường được phép thử tải nhỏ.
- Lệnh mẫu sử dụng cú pháp **Bash/WSL**; với PowerShell, cú pháp nối dòng và quote cần điều chỉnh.

### Preflight: chỉ quan sát, chưa tạo resources

```bash
docker context show
docker version
docker info --format 'daemon={{.Name}} cpus={{.NCPU}} mem={{.MemTotal}}'

docker ps -a --filter 'name=perf-diag'
docker volume ls --filter 'name=perf-diag-lab-data'
docker network ls --filter 'name=perf-diag-lab-net'
```

Các lệnh filter tên có thể trả **matches gần đúng**. Nếu bất cứ tài nguyên nào có vẻ liên quan đã tồn tại, kiểm tra owner/label/ID trước khi chọn tên mới. Không dùng `docker system prune` để dọn “trước lab”.

## 24. Lab CPU: so quota 0,5 CPU với 1 CPU

Chúng ta chạy **cùng một phép tính cố định** trong container, chỉ thay `--cpus`. Mục tiêu không phải tìm điểm benchmark tối đa của host; mục tiêu là quan sát rằng CPU quota có thể ảnh hưởng **wall-clock time** của một workload CPU-bound.

### Thử với quota 0,5 CPU

```bash
docker run \
  --name perf-diag-cpu-half \
  --label training.scope=perf-diag-lab \
  --network none \
  --read-only \
  --cpus=0.5 \
  --memory=192m \
  --pids-limit=64 \
  python:3.12-alpine \
  python -c 'import time; t=time.perf_counter(); n=sum(i*i for i in range(20000000)); print("elapsed_s=%.3f checksum=%d"%(time.perf_counter()-t,n%997))'
```

### Thử với quota 1 CPU

```bash
docker run \
  --name perf-diag-cpu-one \
  --label training.scope=perf-diag-lab \
  --network none \
  --read-only \
  --cpus=1.0 \
  --memory=192m \
  --pids-limit=64 \
  python:3.12-alpine \
  python -c 'import time; t=time.perf_counter(); n=sum(i*i for i in range(20000000)); print("elapsed_s=%.3f checksum=%d"%(time.perf_counter()-t,n%997))'
```

Ở hai lần chạy:

- `checksum` phải giống nhau vì thuật toán/input giống nhau.
- `elapsed_s` có thể khác; khi host còn CPU capacity và quota được áp dụng, 0,5 CPU thường làm workload CPU-bound tốn wall time hơn 1 CPU.
- Tỉ lệ **không bảo đảm đúng 2 lần** vì container startup, host load, CPU scheduling, frequency và VM budget thay đổi.
- `--network none`, `--read-only` và giới hạn memory/PIDs giảm phạm vi ảnh hưởng; không có host ports hoặc volumes.

### Thu evidence sau khi process kết thúc

```bash
docker ps -a --filter 'name=perf-diag-cpu'

docker inspect perf-diag-cpu-half \
  --format 'exit={{.State.ExitCode}} nano_cpus={{.HostConfig.NanoCpus}} memory={{.HostConfig.Memory}}'

docker inspect perf-diag-cpu-one \
  --format 'exit={{.State.ExitCode}} nano_cpus={{.HostConfig.NanoCpus}} memory={{.HostConfig.Memory}}'

docker logs --tail 10 perf-diag-cpu-half
docker logs --tail 10 perf-diag-cpu-one
```

Cả hai được **giữ container object sau khi exit** (không dùng `--rm`) để inspect cấu hình rồi mới dọn. Lệnh `docker stats --no-stream` có ích **trong khi process còn chạy**; vì demo có thể kết thúc nhanh, không yêu cầu phải bắt được một snapshot đẹp.

### Giới hạn của thí nghiệm

Thí nghiệm này đo wall time của **một workload một process**. Nó không trực tiếp đo p99 HTTP, GC, DB wait hoặc scheduler jitter của production. Muốn chứng minh CPU throttle là nguyên nhân sự cố thật, cần so `cpu.stat` delta, RPS, per-request latency, host CPU pressure và performance profile trên **tải đại diện**.

## 25. Lab I/O: ghi 8 MiB có `fsync` vào một named volume thử

Đây là phép thử nhỏ giúp bạn thực hành khái niệm **ghi buffered** khác **durable sync**. Nó **không phải** benchmark thay thế cho database workload thực và không sử dụng file/volume sản xuất.

### Tạo volume chỉ dành cho lab

```bash
docker volume create perf-diag-lab-data
docker volume inspect perf-diag-lab-data
```

Chỉ thực hiện khi preflight xác nhận không có volume cùng tên đã thuộc công việc khác.

### Ghi, sync, đọc và tự xóa đúng file probe

```bash
docker run \
  --name perf-diag-io \
  --label training.scope=perf-diag-lab \
  --network none \
  --read-only \
  --memory=192m \
  --mount type=volume,source=perf-diag-lab-data,target=/scratch \
  python:3.12-alpine \
  python -c '
import os
import time

p = "/scratch/io-probe.dat"
block = b"A" * 65536

started = time.perf_counter()
with open(p, "wb") as output:
    for _ in range(128):
        output.write(block)
    output.flush()
    os.fsync(output.fileno())
write_fsync_s = time.perf_counter() - started

started = time.perf_counter()
with open(p, "rb") as source:
    data = source.read()
read_s = time.perf_counter() - started

assert len(data) == 8 * 1024 * 1024
os.remove(p)
print("write_fsync_s=%.4f read_s=%.4f bytes=%d" %
      (write_fsync_s, read_s, len(data)))
'
```

Ý nghĩa:

- 128 × 65.536 byte = **8 MiB** được ghi vào `/scratch`.
- `os.fsync` yêu cầu đồng bộ file theo ngữ nghĩa của filesystem/storage backend; thời gian trả về không tự bảo đảm data center chống mất điện hoặc hardware cache thực sự durable.
- Lần đọc ngay sau khi ghi **có thể được phục vụ từ page cache**, nên `read_s` không đại diện cold disk read.
- File `io-probe.dat` được xóa **bên trong volume thử** sau khi kiểm tra độ dài; nếu chương trình lỗi giữa chừng, file có thể còn lại trong volume lab.
- Named volume dùng backend theo daemon/context; ở Docker Desktop, thường là storage trong Linux VM, không đồng nhất với bind mount Windows/macOS host.

Đọc cấu hình và kết quả:

```bash
docker inspect perf-diag-io \
  --format 'state={{.State.Status}} exit={{.State.ExitCode}} mounts={{json .Mounts}}'

docker logs --tail 20 perf-diag-io
```

Nếu `exit` khác 0, kiểm tra log và dung lượng/permissions của volume lab; **không chạy cùng benchmark vào database volume thật** để “so tốc độ”.

### Tại sao `fsync` vẫn chưa chứng minh nguyên nhân performance?

Lệnh thực hiện một lần 8 MiB, trong khi ứng dụng thực có thể ghi các transactions 4 KiB, flush WAL, metadata renames, nhiều writers và remote replicas. Cần profiler/traces và backend latency của **workload tương ứng** trước khi quyết định chuyển storage driver hoặc volume plugin.

## 26. Lab network: kiểm tra Docker DNS và HTTP nội bộ mà không mở host port

Ta tạo **một user-defined bridge network riêng** và một HTTP server Python chỉ phục vụ trong network đó.

### Tạo network và server

```bash
docker network create perf-diag-lab-net

docker run -d \
  --name perf-diag-web \
  --label training.scope=perf-diag-lab \
  --network perf-diag-lab-net \
  --read-only \
  --pids-limit=64 \
  python:3.12-alpine \
  python -m http.server 8080 --bind 0.0.0.0 --directory /tmp
```

Container không có `-p`, nghĩa là **không publish HTTP server ra host port**. Docker DNS cho các containers trên cùng user-defined network có thể phân giải tên `perf-diag-web`.

### Đo lookup và request HTTP từ container probe one-off

```bash
docker run --rm \
  --network perf-diag-lab-net \
  --read-only \
  python:3.12-alpine \
  python -c '
import socket
import time
import urllib.request

started = time.perf_counter()
addresses = socket.getaddrinfo(
    "perf-diag-web", 8080, type=socket.SOCK_STREAM)
dns_ms = (time.perf_counter() - started) * 1000

opener = urllib.request.build_opener(
    urllib.request.ProxyHandler({}))
started = time.perf_counter()
with opener.open("http://perf-diag-web:8080/", timeout=5) as response:
    status = response.status
    response.read()
http_ms = (time.perf_counter() - started) * 1000

print("dns_ms=%.2f http_ms=%.2f status=%d endpoints=%d" %
      (dns_ms, http_ms, status, len(addresses)))
'
```

Kỳ vọng:

```text
dns_ms=<giá trị thay đổi> http_ms=<giá trị thay đổi> status=200 endpoints=<số endpoint>
```

Lưu ý `http_ms` đo cả request TCP, HTTP và server processing của **lần gọi thứ hai**; nó không phải RTT TCP thuần. Kết quả DNS và HTTP còn phụ thuộc warmup, Python process startup, DNS cache và VM scheduling. Không lấy số demo làm baseline production.

### Quan sát phía server

```bash
docker logs --tail 20 perf-diag-web

docker inspect perf-diag-web \
  --format 'network={{json .NetworkSettings.Networks}} ports={{json .NetworkSettings.Ports}}'
```

Bạn có thể thấy Python HTTP server log GET request trên stdout/stderr. Nếu probe trả `Connection refused` ngay lúc startup, xem logs và thử lại sau khi server đã ready; đó là **startup readiness race**, không tự chứng minh network bridge chậm.

### Thí nghiệm này không kiểm tra điều gì?

- Không kiểm tra published host ports, NAT từ Internet, TLS, VPN, DNS bên ngoài hoặc ingress load balancing.
- Không kiểm tra performance của Docker overlay network đa host.
- Không kiểm tra database network latency hoặc throughput lớn.
- Không bảo đảm network luôn khỏe dưới concurrency production.

Mục tiêu là biết phân biệt **DNS resolution** với **HTTP response** trong cùng Docker network, không suy ra nguyên nhân từ một phép đo duy nhất.

## 27. Lab cleanup: chỉ xóa tài nguyên tự tạo, sau khi xác minh

Trước khi dọn, xác minh **labels** trên mỗi container:

```bash
docker inspect perf-diag-cpu-half \
  --format '{{index .Config.Labels "training.scope"}}'

docker inspect perf-diag-cpu-one \
  --format '{{index .Config.Labels "training.scope"}}'

docker inspect perf-diag-io \
  --format '{{index .Config.Labels "training.scope"}}'

docker inspect perf-diag-web \
  --format '{{index .Config.Labels "training.scope"}}'
```

Mọi giá trị phải là `perf-diag-lab`. Nếu container không tồn tại do bước trước lỗi, lệnh inspect sẽ thất bại; chỉ dọn những objects đã tạo thành công và đã xác nhận ownership.

Khi đã xác minh đúng resources lab:

```bash
# CPU/IO probes đã exited bình thường.
docker rm perf-diag-cpu-half perf-diag-cpu-one perf-diag-io

# Chỉ dừng/xóa HTTP server của lab đã kiểm tra label.
docker rm -f perf-diag-web

# Sau khi không còn container gắn network và volume này:
docker network rm perf-diag-lab-net

# XÓA volume test; chỉ khi xác minh nó không có dữ liệu cần giữ:
docker volume rm perf-diag-lab-data
```

**Không dùng `docker system prune`, `docker volume prune` hoặc xóa Python image**: các thao tác này có thể tác động project khác. Volume có dữ liệu lab nhưng không phải storage production; không xóa nếu bạn vô tình chọn tên đã được dùng trước đó.

### Tổng kết lab

| Phép thử | Thứ được thay đổi | Bằng chứng | Điều không được suy diễn |
| --- | --- | --- | --- |
| CPU quota | `--cpus=0.5` vs `1.0` | Wall time, config `NanoCpus` | Không kết luận mọi p99 do CPU |
| Volume I/O | File 8 MiB + `fsync` | Thời gian ghi/sync, mount type | Không đồng nhất với DB transaction I/O |
| Docker DNS + HTTP | User-defined bridge, server nội bộ | DNS lookup, HTTP 200, logs | Không kết luận ingress/Internet nhanh |
| Cleanup | Chỉ objects tên/label lab | Objects được xác minh trước khi xóa | Không xóa image/volume/project khác |

## 28. Tình huống thực tế A: CPU% chỉ 50 nhưng ứng dụng đã chạm giới hạn

Một API có cấu hình `cpus: "0.5"`, host còn nhiều logical CPUs. Dưới load cao, `docker stats` báo CPU quanh 50%, p99 cao và requests bắt đầu timeout.

**Đường điều tra:**

1. Kiểm tra `docker inspect` actual `NanoCpus`, quota/period và VM CPU ceiling.
2. Xem `cpu.stat` delta `nr_throttled`/`throttled_usec` trong cửa sổ tải.
3. So p99 với RPS/concurrency, per-request CPU time và GC metrics.
4. So host CPU pressure và các containers khác để loại contention upstream.
5. Thử tăng CPU quota **trên canary/staging**, giữ cùng tải và giới hạn tổng host capacity.
6. Nếu p99 cải thiện đồng thời throttling giảm, tăng cơ sở kết luận CPU quota là bottleneck.

Không tăng `cpus` vô hạn: nếu host/VM đã quá tải, một service được thêm quota có thể lấy tài nguyên của service khác.

## 29. Tình huống thực tế B: Docker Desktop chạy tests rất chậm với bind mount

Ứng dụng Node/Python chạy unit tests với 200.000 file nhỏ. Trên Linux native chỉ vài chục giây, nhưng trên Docker Desktop với repository bind mount từ Windows/macOS, mất vài phút, dù CPU trung bình thấp.

**Giả thuyết:** metadata-heavy filesystem operations băng qua host ↔ Linux VM file-sharing layer.

**Kiểm chứng có kiểm soát:**

1. Đo số file, file size, `stat/open` rates, I/O wait và thời gian từng phase của test.
2. So cùng source/lockfile khi thư mục nằm trong Linux filesystem của WSL hoặc named volume thử **trên staging**, không sửa dữ liệu production.
3. Giữ image, worker count, test inputs, CPU/memory budget và số lần warmup tương đương.
4. Nếu thời gian cải thiện rõ với Linux-backed storage nhưng không khác nhiều khi tăng `cpus`, nguyên nhân có khả năng ở đường file sharing/I/O.
5. Thiết kế dev workflow: source mount phần cần sửa, dependency/cache ở Linux volume, hot reload theo cơ chế được hỗ trợ.

Không tắt antivirus/VPN hay mở quyền toàn host như “giải pháp tối ưu” khi chưa có đánh giá security policy.

## 30. Tình huống thực tế C: DNS nhanh nhưng TTFB cao

Một request gọi `https://api.example.test/ready` có:

```text
time_namelookup  0.003 s
time_connect     0.010 s
time_appconnect  0.035 s
time_starttransfer 1.200 s
time_total       1.210 s
```

Đây là số minh họa **cộng dồn** từ một phép đo `curl`. Sau khi TCP/TLS hoàn tất, khoảng thời gian đến byte đầu còn lớn. Vậy không hợp lý nếu lập tức kết luận DNS hoặc veth bridge là bottleneck.

Cần xem:

- Ingress queue, connection pool, server accept backlog.
- App traces: CPU, lock, GC, downstream HTTP/DB/cache.
- DB slow query/connection wait hoặc storage fsync.
- Host/VM CPU throttling và memory pressure.
- Proxy retries hoặc authentication middleware.

Có thể client ↔ ingress ở bên ngoài chậm do network congestion, nhưng số liệu hiện tại chỉ đưa ra **đường ưu tiên điều tra**, không loại mọi khả năng khác.

## 31. Tình huống thực tế D: container nhanh, người dùng ngoài chậm

Bên trong container, request tới `127.0.0.1:8080` mất 20 ms. Từ host tới published port mất 30 ms. Từ mạng Internet của người dùng mất 900 ms.

Những điểm cần xác minh:

1. DNS/TLS handshake và connection reuse ở client.
2. LB/CDN/proxy caching/routing, địa lý và đường VPN.
3. Host port bind/interface; security group/firewall.
4. Packet loss/retransmits/MTU trên đường client ↔ host.
5. Gateway request queue hoặc WAF inspection.
6. Client network bandwidth và response payload size.

Chuyển container sang `--network host` sẽ không tự chữa mọi chậm ở Internet hoặc proxy. Trước khi thay network mode, cần **so đường đo và rủi ro an ninh**.

## 32. Tình huống thực tế E: tăng memory container nhưng app vẫn chậm

Container được tăng `mem_limit` từ 512 MiB lên 2 GiB nhưng p99 không cải thiện. Host chạy Docker Desktop Linux VM chỉ còn rất ít RAM thực do nhiều ứng dụng khác và desktop backend sử dụng swap.

**Đường điều tra:**

- Kiểm tra cgroup memory events và thực tế app heap/GC.
- So Docker VM memory budget/host pressure, swap/page faults.
- Quan sát backend disk pressure nếu swap đang I/O mạnh.
- Xem CPU contention do nhiều threads GC hoặc memory reclaim.
- Tách test trên host/VM có đủ headroom, cùng tải.
- Nếu ứng dụng không sử dụng hết 512 MiB nhưng DB call đang chậm, tăng memory limit là sai nút cổ chai.

Không gắn nhãn Docker Engine bị leak chỉ vì OS host báo RAM trống giảm; page cache và VM memory reclamation cần được hiểu theo từng backend.

## 33. Tình huống thực tế F: nhiều replicas nhưng tổng throughput không tăng

Bạn scale API từ 1 lên 4 containers trên một Docker host, nhưng throughput giữ nguyên trong khi p99 tăng.

Khả năng:

- Bốn replicas tranh **cùng host CPU/VM CPU budget**.
- Database/queue là bottleneck, tổng connection pool tăng quá mức.
- Storage shared volume chịu thêm concurrent writes/locking.
- Gateway chưa route traffic đều hoặc readiness sai.
- Một service có fixed host port gây scale failure hoặc chỉ một replica thực sự serving.
- Các replicas dùng cùng non-thread-safe external resource.

Để kiểm chứng, so CPU/GC per replica, host PSI, DB pool/slow queries, request distribution và total system throughput. **Scale chỉ hữu ích khi tài nguyên chia sẻ bên dưới còn đủ năng lực**.

## 34. Checklist tối ưu hiệu năng có bằng chứng

### Trước khi thay đổi

- [ ] Có SLO/SLI rõ: p95/p99, throughput, error rate và client path.
- [ ] Có workload đại diện, warmup và phương pháp lặp lại nhất quán.
- [ ] Đã xác minh Docker context/daemon/VM backend/target architecture.
- [ ] Ghi image ID/digest, Compose config và runtime resource limits.
- [ ] Có container CPU throttling/memory events và host CPU/PSI evidence.
- [ ] Đã xác định storage type/backing device và mức I/O latency.
- [ ] Đã đo DNS/TCP/TLS/TTFB hoặc service dependency spans.
- [ ] Đã xem Docker Desktop/WSL/VM budget/file sharing nếu liên quan.
- [ ] Không có nguy cơ mất dữ liệu khi thử nghiệm hoặc restart/recreate.
- [ ] Có owner, change scope, rollback và time-window.

### Trong thử nghiệm

- [ ] Chỉ thay **một biến quan trọng** nếu có thể.
- [ ] Test chạy trên staging/canary hoặc host được phê duyệt.
- [ ] CPU/memory/storage/network limits bảo vệ workload khác.
- [ ] Không chạy benchmark phá dữ liệu, flush cache hoặc stress production.
- [ ] Ghi timestamps, RPS/concurrency, số lần lặp, điều kiện warm/cold.
- [ ] Thu both app metrics và host/VM/backend metrics cùng lúc.
- [ ] Không mở socket/privileges hoặc tắt security controls như đường tắt.
- [ ] Có ngưỡng dừng test nếu latency/error rate xấu đi.

### Sau thay đổi

- [ ] So p95/p99 ở **cùng throughput và error rate**, không cherry-pick kết quả.
- [ ] Kiểm tra data correctness, không chỉ latency.
- [ ] Ghi limits/backends/image ID thật đang chạy sau recreate.
- [ ] Quan sát một khoảng đủ dài để thấy cold/warm và peak load.
- [ ] Đưa thay đổi vào Compose/IaC/release config, tránh drift thủ công.
- [ ] Cập nhật runbook/alerts và giới hạn quan sát phù hợp.
- [ ] Rollback nếu không đạt lợi ích hoặc xuất hiện ảnh hưởng phụ.

## 35. Những hiểu nhầm thường gặp

| Nhận định | Đúng hay sai? | Giải thích |
| --- | --- | --- |
| “CPU 50% nghĩa còn nửa CPU chưa dùng.” | **Sai trong nhiều tình huống** | Container quota 0,5 CPU có thể đang bị throttle khi hiển thị ~50% |
| “CPU% hơn 100 là Docker sai.” | **Sai** | Container có thể dùng nhiều logical CPUs |
| “CPU thấp nghĩa không có bottleneck.” | **Sai** | Có thể chờ DB/network/lock/disk hoặc một thread chạm 1 core |
| “Load average là phần trăm CPU.” | **Sai** | Là chỉ số scheduling/load, không trực tiếp là utilization % |
| “Tăng `--cpu-shares` luôn tăng hard CPU limit.” | **Sai** | Shares/weight là tương đối khi cạnh tranh |
| “CPU quota và CPU affinity là một.” | **Sai** | Quota giới hạn thời gian, affinity giới hạn CPU IDs |
| “`nr_throttled` > 0 nghĩa ngay lập tức có sự cố.” | **Sai** | Cần delta, thời lượng và tương quan p99/SLO |
| “Container có `mem_limit: 8g` thì Docker Desktop VM tự có 8 GiB.” | **Sai** | VM/host là ceiling riêng |
| “Không thấy OOMKilled nghĩa memory không thể làm chậm.” | **Sai** | GC, swap, reclaim, memory pressure có thể chậm trước OOM |
| “`docker stats MEM USAGE` bằng chính xác app heap.” | **Sai** | Accounting gồm cache/native và cách CLI tính khác |
| “`docker stats BLOCK I/O` là IOPS/latency của SSD.” | **Sai** | Chủ yếu là lượng I/O được thống kê; cần backend metrics |
| “`docker ps --size` bao gồm mọi named volume.” | **Sai** | Writable layer khác dữ liệu volume |
| “Named volume luôn nhanh hơn bind mount.” | **Sai** | Phụ thuộc backend; đặc biệt Desktop host sharing là một trường hợp |
| “`.dockerignore` loại runtime bind mount chậm.” | **Sai** | Chỉ ảnh hưởng build context |
| “`fsync` trả nhanh chứng minh dữ liệu an toàn khi cả datacenter mất điện.” | **Sai** | Durability còn tùy backend/hardware/replication |
| “Docker bridge mặc nhiên tạo network latency rất lớn.” | **Không có cơ sở** | Phải đo phần bridge/NAT so với những lớp khác |
| “`localhost` trong container là laptop của tôi.” | **Sai** | Là container namespace; có ngoại lệ theo network mode |
| “`EXPOSE` tương đương publish host port.” | **Sai** | Metadata cổng khác `-p`/Compose `ports` |
| “DNS nhanh nghĩa TCP/TLS/server cũng nhanh.” | **Sai** | Các giai đoạn độc lập và có thể chồng lấp |
| “`curl time_starttransfer` chỉ đo CPU của ứng dụng.” | **Sai** | Còn queue, downstream, transfer request và protocol |
| “`time_total` luôn bằng tổng các time_* của curl.” | **Sai** | Nhiều time_* là mốc cộng dồn |
| “`docker stats NET I/O` là băng thông mạng tức thời.” | **Sai** | Thường là bytes tích lũy theo các interfaces được thống kê |
| “Docker context ở laptop mô tả storage host laptop.” | **Sai** | Daemon có thể chạy ở VM/remote host |
| “Docker Desktop cập nhật thì image đã build trở thành native arm64.” | **Sai** | Image platform riêng, có thể emulation |
| “Tăng replicas là latency sẽ luôn giảm.” | **Sai** | Shared DB/host CPU/network/volume có thể bị bão hòa hơn |
| “`--network host` là bước đầu hợp lý để tối ưu.” | **Sai** | Thay đổi bảo mật/port semantics, chưa chứng minh bottleneck |
| “Tắt antivirus hoặc security controls là phép thử an toàn.” | **Không mặc định** | Phải đánh giá rủi ro và policy, dùng môi trường test |
| “Một benchmark đơn lẻ đủ kết luận p99 production.” | **Sai** | Cần lặp lại, workload đại diện, baseline và confidence |
| “Restart daemon là cách nhanh nhất để sửa mọi performance issue.” | **Sai** | Có thể gây downtime, mất transient evidence và không xử lý gốc |
| “`down -v` chỉ xóa container để chạy nhanh hơn.” | **Sai nguy hiểm** | Có thể xóa named/anonymous volumes và dữ liệu |
| “I/O chậm nghĩa phải tăng disk throughput.” | **Không chắc** | Nút nghẽn có thể là p99 fsync, metadata, lock hoặc RTT |
| “Ứng dụng chậm trong Docker chắc do Docker Engine.” | **Sai** | Chưa tách code/dependencies/host/VM/network/storage |

## 36. Câu hỏi và bài tập tự kiểm tra

**Bài 1 – CPU 50%.** Một API có `--cpus=0.5`, `docker stats` cho CPU khoảng 50%, p99 tăng khi RPS tăng. Có thể kết luận còn nhiều CPU rảnh trong quota không? Bằng chứng nào cần thu thêm?

**Bài 2 – CPU hơn 100%.** Một container hiển thị CPU 240%. Tại sao con số này có thể hợp lý? Cần so với điều gì để biết host/VM đã bão hòa?

**Bài 3 – Quota vs shares.** Giải thích khác nhau giữa `--cpus=0.5` và `--cpu-shares=512` trong trường hợp host đang rảnh và khi nhiều workloads cạnh tranh.

**Bài 4 – Một thread quá tải.** Host có 16 logical CPUs, tổng CPU không cao nhưng API p99 xấu. Một thread hot loop có thể là nguyên nhân không? Làm thế nào kiểm tra mà không tăng memory vô hạn?

**Bài 5 – Throttling.** `cpu.stat` có `nr_throttled=10000`. Đó là bằng chứng CPU đang bị throttle liên tục **ở thời điểm hiện tại** chưa? Cần đo gì?

**Bài 6 – GC và memory.** Container không `OOMKilled` nhưng thời gian GC tăng cùng lúc p99 xấu. Nêu ít nhất bốn nguồn dữ liệu nên kiểm tra.

**Bài 7 – VM giới hạn tài nguyên.** Máy Windows có 32 GiB RAM, container `mem_limit=12g` nhưng Linux VM/WSL backend còn thiếu bộ nhớ. Tại sao việc tăng container limit có thể không giúp?

**Bài 8 – Volume vs writable layer.** Hai ứng dụng ghi cùng lượng file: một ghi vào writable layer, một ghi vào named volume. Có thể khẳng định phép thử named volume luôn nhanh hơn không? Vì sao?

**Bài 9 – `fsync`.** Lab ghi 8 MiB, `fsync` mất 20 ms và read lại mất 2 ms. Có thể kết luận disk đọc 4 GiB/s ổn định dưới mọi tải không? Nêu yếu tố page cache và workload.

**Bài 10 – Docker Desktop bind mount.** Tests chạy chậm khi mount thư mục Windows vào Linux container. Bạn sẽ thiết kế benchmark đối chứng nào để phân biệt file-sharing overhead với CPU bottleneck?

**Bài 11 – Curl timings.** Kết quả `time_namelookup=0.005`, `time_connect=0.012`, `time_starttransfer=1.5`. Bước điều tra nào nên ưu tiên?

**Bài 12 – DNS vs TCP.** DNS lookup 500 ms nhưng TCP connect sau đó 10 ms. Những nguyên nhân khả dĩ và cách thu bằng chứng DNS là gì?

**Bài 13 – `localhost`.** API container gọi `localhost:5432` để truy cập database container khác trong Compose và thất bại. Lỗi mô hình là gì? Cách định danh service nào phù hợp?

**Bài 14 – Port publishing.** API trên cổng container 8080, Compose publish `127.0.0.1:18080:8080`. Tại sao client từ mạng Internet không truy cập trực tiếp được dù local host test thành công?

**Bài 15 – Scale.** Tăng API từ 2 lên 8 replicas nhưng p99 tăng. Nêu các bottlenecks có thể xuất hiện ở host CPU, DB, gateway và shared volume.

**Bài 16 – cgroup v2.** `cpu.max` là `50000 100000`. Diễn giải giới hạn và cho biết parent cgroup/VM vẫn có thể áp đặt trần khác thế nào.

**Bài 17 – Disk full.** `docker system df` không lớn nhưng `df -h` gần đầy. Những thành phần nào cần kiểm tra, ngoài Docker image layers?

**Bài 18 – Lab CPU.** Hai lần chạy cùng phép tính với quota 0,5 và 1 CPU cho thời gian khác nhau. Kết luận tối đa có thể đưa ra là gì? Những yếu tố nào ngăn việc coi đó là p99 HTTP production?

**Bài 19 – Lab network.** `getaddrinfo("perf-diag-web")` thành công, HTTP 200 trong Docker bridge network. Điều này chưa chứng minh được loại đường đi network nào?

**Bài 20 – Incident.** Bạn nhận yêu cầu “Docker chậm, tăng mọi resource limits và restart toàn host”. Hãy đề xuất quy trình 6 bước có bằng chứng và khả năng rollback.

### Đáp án định hướng

1. Không; 50% có thể đã chạm quota nửa CPU. Kiểm tra actual `NanoCpus`, `cpu.stat` deltas, p99/RPS và VM/host headroom.
2. Docker có thể tính khoảng 100%/logical CPU, container đang dùng hơn hai CPUs. Xem `NCPU` daemon/VM, cpu quota/cpuset và host pressure.
3. `--cpus` là hard quota trung bình theo chu kỳ; shares là tỷ trọng tương đối khi cạnh tranh, không phải hard cap như vậy.
4. Có. Xem per-thread CPU/profile, queue/concurrency và hot code paths; tăng tổng CPUs chưa chắc giúp một thread.
5. Chưa. Counter tích lũy từ thời điểm trước; cần delta `nr_throttled`/`throttled_usec` trong đúng cửa sổ và so latency.
6. Runtime heap/GC pauses, cgroup memory.current/events, host/VM PSI/swap, page faults và memory limit.
7. Host/VM memory ceiling không tăng theo container limit; cần xem memory budget, cache/swap/reclaim và app working set.
8. Không. Storage driver/backing filesystem, cache, file sizes, IO pattern và host/VM topology quyết định.
9. Không. Read gần nhất có thể hoàn toàn trong page cache; 8 MiB không đại diện steady-state random I/O, disk queue và p99 latency.
10. So cùng commit/lockfile/image, load và VM budget với source trên host-shared path và Linux filesystem/named volume trên môi trường test; đo metadata I/O và CPU.
11. TTFB cao sau connect nhanh, ưu tiên gateway queue, app CPU/lock, DB/downstream trace; `curl` times là mốc cộng dồn.
12. Resolver/upstream, VPN/proxy, search domain hoặc IPv6 fallback; xem DNS timings, resolver config, logs và thử từ đúng network namespace.
13. `localhost` là chính API container. Dùng Compose service name `db` khi cùng Docker network và đúng port/service readiness.
14. Host port chỉ bind loopback daemon host, không công bố ra interface public; cần ingress/port strategy được bảo vệ.
15. Host CPU contention, DB pool/query locks, gateway route imbalance, storage contention và giới hạn shared dependencies.
16. Quota 50.000/100.000 microseconds tương đương ~0,5 CPU; cgroup cha/VM vẫn có thể hạn chế khả năng thực thi.
17. Journald, bind mounts, host files, build caches, logging backends và inode usage; so cả `df -h` và `df -i`.
18. CPU quota ảnh hưởng phép tính CPU-bound trong điều kiện lab, không trực tiếp chứng minh latency ứng dụng thực; host frequency, load, JIT, network/DB khác.
19. Chưa chứng minh host port NAT, Internet, overlay multi-host, VPN/TLS hoặc gateway failover hiệu quả.
20. Xác định SLO/scope, thu state/config/metrics, đo bottleneck theo tầng, đặt giả thuyết có kiểm chứng, thử một thay đổi canary và đo lại/rollback theo tiêu chí.

## Tài liệu tham khảo

- [Docker Docs – Resource constraints](https://docs.docker.com/engine/containers/resource_constraints/): CPU, memory và các cách giới hạn tài nguyên.
- [Docker CLI – docker container stats](https://docs.docker.com/reference/cli/docker/container/stats/): CPU, memory, network và block I/O metrics.
- [Docker CLI – docker inspect](https://docs.docker.com/reference/cli/docker/inspect/): runtime configuration, state và mounts.
- [Docker Compose Specification – Services](https://docs.docker.com/reference/compose-file/services/): `cpus`, `mem_limit`, `pids_limit` và các cấu hình khác.
- [Docker Docs – Storage drivers](https://docs.docker.com/engine/storage/drivers/): writable layers, copy-on-write và filesystem behavior.
- [Docker Docs – Volumes](https://docs.docker.com/engine/storage/volumes/): quản lý dữ liệu và volume drivers.
- [Docker Docs – Bind mounts](https://docs.docker.com/engine/storage/bind-mounts/): host paths, file sharing và mounts.
- [Docker Docs – Networking](https://docs.docker.com/engine/network/): bridge, DNS và kết nối container.
- [Docker Docs – Docker Desktop with WSL 2](https://docs.docker.com/desktop/features/wsl/): kiến trúc backend, tích hợp WSL và hướng dẫn về filesystem.
- [Docker Docs – Docker contexts](https://docs.docker.com/engine/manage-resources/contexts/): daemon endpoint và remote context.
- [Docker Docs – Docker events](https://docs.docker.com/reference/cli/docker/system/events/): sự kiện container, OOM và health.
- [Linux kernel documentation – cgroup v2](https://docs.kernel.org/admin-guide/cgroup-v2.html): CPU quota/stat, memory controllers và pressure.
- [Linux kernel documentation – PSI](https://docs.kernel.org/accounting/psi.html): số đo stall do CPU/memory/I/O.
- [Microsoft Learn – Advanced settings for WSL](https://learn.microsoft.com/en-us/windows/wsl/wsl-config): các cấu hình VM toàn cục, khác biệt giữa `wsl.conf` và `.wslconfig`.
- [curl – Write-out variables](https://curl.se/docs/manpage.html#-w): `time_namelookup`, `time_connect`, `time_appconnect`, `time_starttransfer` và `time_total`.

## Kết luận

**Ứng dụng chậm trong Docker là vấn đề đo lường nhiều tầng, không phải bằng chứng Docker Engine chậm.** CPU có thể bị throttling dù `CPU %` trông thấp, memory pressure làm GC/swap tăng trước khi OOM, disk I/O có thể chậm ở `fsync` hoặc metadata dù throughput cao, network có thể chậm ở DNS/TCP/TLS/ingress hoặc thực ra đang chờ database. Với Docker Desktop, lớp Linux VM/WSL, file sharing và image architecture còn làm điều kiện benchmark khác Linux native.

Để xử lý có cơ sở, hãy thu **p95/p99, throughput, error**, xác nhận daemon/context và VM resource ceilings, đối chiếu `docker stats` với cgroup counters, host PSI/I/O metrics và traces. Dùng các phép thử tách biệt để phân biệt CPU quota, storage backend và network path; kiểm soát data, tải, cache, container ID và timestamp. Không vội thay network mode, tăng resource limits hàng loạt, bật đặc quyền hoặc reset Docker daemon.

Khi đã xác định bottleneck, thử **một thay đổi có kiểm soát**, giữ đường rollback, đo lại cùng điều kiện và xác minh cả tính đúng đắn của dữ liệu. Một quy trình chẩn đoán tốt không chỉ cải thiện tốc độ ở một lần thử, mà còn tạo được bằng chứng vì sao thay đổi đó làm ứng dụng nhanh hơn và sẽ tiếp tục hoạt động ổn định khi triển khai thực tế.
